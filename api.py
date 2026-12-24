from __future__ import annotations

from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from db import MacroSeries, get_session
from ingest import run_ingest

DB_PATH = "macropulse.db"
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="MacroPulse API", version="3.0.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


CORTE_RESTRITIVO = 6.0
LEITURAS = {
    "restritivo": {
        "titulo": "Juro real restritivo",
        "renda_fixa": "Favorece pós-fixados e títulos IPCA+ de carrego elevado.",
        "renda_variavel": "Exige seletividade; há pressão sobre duration longa e alavancagem.",
    },
    "moderado": {
        "titulo": "Juro real moderado ou acomodatício",
        "renda_fixa": "Atenção ao risco de reinvestimento; avaliar prefixados e IPCA+.",
        "renda_variavel": "Ambiente mais construtivo para lucros e múltiplos.",
    },
}


def ipca_acumulado_12m(mensal: pd.Series) -> pd.Series:
    """Composição das 12 últimas variações mensais, em %."""
    return ((1 + mensal / 100).rolling(12).apply(lambda x: x.prod(), raw=True) - 1) * 100


def juro_real(selic: float, ipca: float) -> float:
    """Equação de Fisher, com entradas e saída em %."""
    return ((1 + selic / 100) / (1 + ipca / 100) - 1) * 100


def _ler_banco() -> list:
    session = get_session(Path(DB_PATH))
    try:
        return session.query(
            MacroSeries.series_code, MacroSeries.series_name, MacroSeries.ref_date, MacroSeries.value
        ).order_by(MacroSeries.ref_date).all()
    finally:
        session.close()


def _pontos(serie: pd.Series) -> list[list]:
    return [[d.strftime("%Y-%m-%d"), round(float(v), 4)] for d, v in serie.items()]


def _cartao(serie: pd.Series, anterior: pd.Series, percentual: bool = False, mini: pd.Series | None = None) -> dict:
    """Último valor, variação contra a última observação de `anterior` e minigráfico."""
    if serie.empty:
        return {"valor": None, "variacao": None, "data": None, "mini": []}
    atual = float(serie.iloc[-1])
    variacao = None
    if not anterior.empty:
        base = float(anterior.iloc[-1])
        variacao = (atual / base - 1) * 100 if percentual else atual - base
    return {
        "valor": atual,
        "variacao": variacao,
        "data": serie.index[-1].strftime("%Y-%m-%d"),
        "mini": [round(float(v), 4) for v in (serie.tail(60) if mini is None else mini)],
    }


def montar_painel(rows: list) -> dict:
    df = pd.DataFrame(rows, columns=["code", "name", "date", "value"])
    df["date"] = pd.to_datetime(df["date"])
    series = {n: g.set_index("date")["value"] for n, g in df.groupby("name")}
    vazia = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    selic = series.get("Selic_Meta", vazia)
    usd = series.get("USD_BRL", vazia)
    ipca = ipca_acumulado_12m(series.get("IPCA_Mensal", vazia)).dropna()

    # Juro real mensal: Selic vigente no fim de cada mês contra o IPCA 12m daquele mês.
    fim_do_mes = ipca.index + pd.offsets.MonthEnd(0)
    real = pd.Series(
        [juro_real(selic[:fim].iloc[-1], v) if not selic[:fim].empty else None for fim, v in zip(fim_do_mes, ipca)],
        index=ipca.index,
        dtype=float,
    ).dropna()
    # O cartão usa a Selic de hoje, que pode ser mais recente que o último IPCA.
    real_atual = real.copy()
    if not real.empty:
        real_atual.iloc[-1] = juro_real(selic.iloc[-1], ipca.iloc[-1])

    return {
        "cartoes": {
            "selic": _cartao(
                selic,
                selic[selic != selic.iloc[-1]] if not selic.empty else vazia,
                mini=selic[selic.index[-1] - pd.DateOffset(years=1) :] if not selic.empty else vazia,
            ),
            "ipca_12m": _cartao(ipca, ipca.iloc[:-1]),
            "juro_real": _cartao(real_atual, real_atual.iloc[:-1]),
            "usd_brl": _cartao(usd, usd[: usd.index[-1] - pd.Timedelta(days=30)] if not usd.empty else vazia, True),
        },
        "series": {
            "selic": _pontos(selic),
            "ipca_12m": _pontos(ipca),
            "juro_real": _pontos(real),
            "usd_brl": _pontos(usd),
        },
        "regimes": {"corte": CORTE_RESTRITIVO, **LEITURAS},
        "fallback": bool(df["code"].str.endswith("_demo").any()),
    }


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/ingest")
def trigger_ingest() -> dict:
    return {"status": run_ingest(DB_PATH)}


@app.get("/api/dashboard")
def get_dashboard() -> dict:
    rows = _ler_banco()
    if not rows:
        run_ingest(DB_PATH)
        rows = _ler_banco()
    if not rows:
        raise HTTPException(503, "Nenhum dado disponível.")
    return montar_painel(rows)
