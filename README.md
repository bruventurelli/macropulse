# MacroPulse — Painel de Indicadores Macroeconômicos (Private Banking)

Pipeline em Python + SQL + Streamlit para coleta, armazenamento e leitura macroeconômica (Selic, IPCA, câmbio e juros reais), com fallback local para demonstração sem rede.

## Funcionalidades
- Coleta de séries do SGS/BCB (Selic meta `432`, IPCA mensal `433`, USD/BRL `1`) com fallback offline reproduzível.
- Persistência em SQLite via SQLAlchemy (`macro_series`) e atualização incremental.
- Cálculo de juro real aproximado e leitura qualitativa para renda fixa e renda variável.
- Dashboard interativo em **Streamlit** (`app.py`).

## Como executar
```bash
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe ingest.py
.\.venv\Scripts\python.exe -m streamlit run app.py