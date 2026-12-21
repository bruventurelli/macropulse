from __future__ import annotations

from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from db import get_session
from ingest import regime_reading, run_ingest

app = FastAPI(title="MacroPulse API", version="2.0.0")
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/ingest")
def trigger_ingest() -> dict:
    status = run_ingest("macropulse.db")
    return {"status": status}


@app.get("/api/dashboard")
def get_dashboard() -> dict:
    session = get_session(Path("macropulse.db"))
    try:
        rows = session.execute(
            text("SELECT series_name, ref_date, value FROM macro_series ORDER BY ref_date")
        ).fetchall()
    finally:
        session.close()

    if not rows:
        status = run_ingest("macropulse.db")
        session = get_session(Path("macropulse.db"))
        try:
            rows = session.execute(
                text("SELECT series_name, ref_date, value FROM macro_series ORDER BY ref_date")
            ).fetchall()
        finally:
            session.close()
    else:
        status = {}

    df = pd.DataFrame(rows, columns=["series_name", "ref_date", "value"])
    pivot = df.pivot(index="ref_date", columns="series_name", values="value").ffill()

    selic = float(pivot["Selic_Meta"].iloc[-1]) if "Selic_Meta" in pivot else 14.0
    ipca_12m = float(pivot["IPCA_Mensal"].tail(12).sum()) if "IPCA_Mensal" in pivot else 4.5
    usd_brl = float(pivot["USD_BRL"].iloc[-1]) if "USD_BRL" in pivot else 5.5
    reading = regime_reading(selic, ipca_12m)

    recent_pivot = pivot.tail(36)
    series_payload = {
        "dates": [str(d) for d in recent_pivot.index],
        "Selic_Meta": [
            round(float(v), 4) for v in recent_pivot.get("Selic_Meta", pd.Series(dtype=float)).fillna(0)
        ],
        "IPCA_Mensal": [
            round(float(v), 4) for v in recent_pivot.get("IPCA_Mensal", pd.Series(dtype=float)).fillna(0)
        ],
        "USD_BRL": [
            round(float(v), 4) for v in recent_pivot.get("USD_BRL", pd.Series(dtype=float)).fillna(0)
        ],
    }

    recent_rows = [
        {"series_name": r[0], "ref_date": str(r[1]), "value": float(r[2])}
        for r in reversed(rows[-20:])
    ]

    return {
        "ingest_status": status,
        "kpis": {
            "selic": selic,
            "ipca_12m": ipca_12m,
            "usd_brl": usd_brl,
            "real_rate_approx": reading["real_rate_approx"],
        },
        "regime": reading,
        "series": series_payload,
        "recent_rows": recent_rows,
    }