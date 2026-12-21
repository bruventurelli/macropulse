import pandas as pd
import streamlit as st
from sqlalchemy import text

from db import get_session
from ingest import regime_reading, run_ingest

st.set_page_config(page_title="MacroPulse", layout="wide")
st.title("MacroPulse — Monitor Macro para Private Banking")

if st.button("Atualizar series"):
    st.success(f"Atualizacao concluida: {run_ingest()}")

session = get_session()
rows = session.execute(
    text("SELECT series_name, ref_date, value FROM macro_series ORDER BY ref_date")
).fetchall()
session.close()

if not rows:
    st.info("Banco vazio. Execute `python ingest.py` ou clique em Atualizar series.")
else:
    df = pd.DataFrame(rows, columns=["series_name", "ref_date", "value"])
    pivot = df.pivot(index="ref_date", columns="series_name", values="value").ffill()
    st.line_chart(pivot)

    selic = float(pivot["Selic_Meta"].iloc[-1]) if "Selic_Meta" in pivot else 14.0
    ipca_12m = float(pivot["IPCA_Mensal"].tail(12).sum()) if "IPCA_Mensal" in pivot else 4.5
    reading = regime_reading(selic, ipca_12m)

    c1, c2, c3 = st.columns(3)
    c1.metric("Selic Meta (% a.a.)", f"{selic:.2f}%")
    c2.metric("IPCA 12m aprox. (%)", f"{ipca_12m:.2f}%")
    c3.metric("Juro Real Aprox.", reading["real_rate_approx"])

    st.write(f"**Leitura:** {reading['stance']}")
    st.write(f"- **Renda Fixa:** {reading['renda_fixa']}")
    st.write(f"- **Renda Variavel:** {reading['renda_variavel']}")