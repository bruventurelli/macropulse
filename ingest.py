from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

from db import MacroSeries, get_session

SERIES_MAP = {
    "432": "Selic_Meta",
    "433": "IPCA_Mensal",
    "1": "USD_BRL",
}


def fetch_sgs(code: str, timeout: int = 8) -> pd.DataFrame:
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados?formato=json"
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    rows = resp.json()[-120:]
    df = pd.DataFrame(rows)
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
            try:
                df = fetch_sgs(code)
                status[name] = "bcb_sgs"
            except Exception:
                df = fallback_series(code)
                status[name] = "fallback_demo"

            existing = {
                r.ref_date
                for r in session.query(MacroSeries.ref_date).filter_by(series_code=code).all()
            }
            for row in df.itertuples(index=False):
                if row.ref_date not in existing:
                    session.add(
                        MacroSeries(
                            series_code=code,
                            series_name=name,
                            ref_date=row.ref_date,
                            value=float(row.value),
                        )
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