from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests
from datetime import date, timedelta

from db import MacroSeries, get_session

SERIES_MAP = {
    "432": "Selic_Meta",
    "433": "IPCA_Mensal",
    "1": "USD_BRL",
}


def fetch_sgs(code: str, timeout: int = 20) -> pd.DataFrame:
    # O SGS exige intervalo de datas (máximo de 10 anos) nas séries diárias.
    hoje = date.today()
    resp = requests.get(
        f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados",
        params={
            "formato": "json",
            "dataInicial": (hoje - timedelta(days=3650)).strftime("%d/%m/%Y"),
            "dataFinal": hoje.strftime("%d/%m/%Y"),
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    df = pd.DataFrame(resp.json())
    df["ref_date"] = pd.to_datetime(df["data"], format="%d/%m/%Y").dt.date
    df["value"] = df["valor"].astype(float)
    return df[["ref_date", "value"]]


def fallback_series(code: str) -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", periods=12, freq="MS").date
    values_map = {
        "432": [12.25, 13.25, 14.25, 14.25, 14.75, 15.0, 15.0, 15.0, 14.75, 14.5, 14.25, 14.0],
        "433": [0.16, 1.31, 0.56, 0.43, 0.26, 0.24, 0.26, -0.02, 0.48, 0.09, 0.35, 0.42],
        "1": [5.85, 5.78, 5.72, 5.68, 5.64, 5.52, 5.58, 5.49, 5.44, 5.55, 5.61, 5.59],
    }
    vals = values_map.get(code, [0.0] * len(dates))
    return pd.DataFrame({"ref_date": dates, "value": vals})


def run_ingest(db_path_str: str = "macropulse.db") -> dict[str, str]:
    session = get_session(Path(db_path_str))
    status: dict[str, str] = {}
    try:
        for code, name in SERIES_MAP.items():
            # Dados de demonstração usam o sufixo _demo para nunca se misturarem aos reais.
            demo_code = f"{code}_demo"
            query = session.query(MacroSeries)
            try:
                df = fetch_sgs(code)
                stored_code, status[name] = code, "bcb_sgs"
                query.filter(MacroSeries.series_code.in_([code, demo_code])).delete()
            except Exception:
                if query.filter_by(series_code=code).first():
                    status[name] = "cache"
                    continue
                df = fallback_series(code)
                stored_code, status[name] = demo_code, "fallback_demo"
                query.filter_by(series_code=demo_code).delete()

            session.add_all(
                MacroSeries(series_code=stored_code, series_name=name, ref_date=r.ref_date, value=float(r.value))
                for r in df.itertuples(index=False)
            )
        session.commit()
    finally:
        session.close()
    return status


def regime_reading(selic_pct: float, ipca_12m_pct: float) -> dict[str, str]:
    real_rate = selic_pct - ipca_12m_pct
    if real_rate >= 6.0:
        stance = "Juro real restritivo"
        rf = "Favorece pos-fixados e titulos IPCA+ de carrego elevado."
        rv = "Exige seletividade; pressao sobre duration longa e alavancagem."
    else:
        stance = "Juro real moderado/acomodatício"
        rf = "Atencao ao risco de reinvestimento; avaliar pre-fixados/IPCA+."
        rv = "Ambiente mais construtivo para lucros e multiplos."
    return {
        "real_rate_approx": f"{real_rate:.2f} p.p.",
        "stance": stance,
        "renda_fixa": rf,
        "renda_variavel": rv,
    }


if __name__ == "__main__":
    print(run_ingest())