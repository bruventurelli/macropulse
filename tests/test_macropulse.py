from pathlib import Path

from ingest import regime_reading, run_ingest


def test_ingest_and_regime(tmp_path: Path):
    db_file = tmp_path / "test_macro.db"
    status = run_ingest(str(db_file))
    assert set(status.keys()) == {"Selic_Meta", "IPCA_Mensal", "USD_BRL"}
    assert db_file.exists()

    reading = regime_reading(selic_pct=14.0, ipca_12m_pct=4.5)
    assert "9.50" in reading["real_rate_approx"]

def test_ipca_12m_composto_e_fisher():
    import pandas as pd

    from api import ipca_acumulado_12m, juro_real

    ipca = ipca_acumulado_12m(pd.Series([1.0] * 12)).iloc[-1]
    assert abs(ipca - 12.682503) < 1e-5
    assert abs(juro_real(15.0, 5.0) - 9.52381) < 1e-4


def test_fallback_e_substituido_por_dados_reais(tmp_path, monkeypatch):
    import api
    import ingest

    def sem_rede(code, timeout=20):
        raise OSError("sem rede")

    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(ingest, "fetch_sgs", sem_rede)
    offline = api.get_dashboard()
    assert offline["fallback"] is True
    assert offline["cartoes"]["ipca_12m"]["valor"] is not None

    monkeypatch.setattr(ingest, "fetch_sgs", lambda code, timeout=20: ingest.fallback_series(code))
    ingest.run_ingest(api.DB_PATH)
    assert api.get_dashboard()["fallback"] is False

    monkeypatch.setattr(ingest, "fetch_sgs", sem_rede)
    assert set(ingest.run_ingest(api.DB_PATH).values()) == {"cache"}


def test_painel_traz_leituras_e_selic_de_um_ano():
    from datetime import date

    from api import montar_painel

    rows = [("432", "Selic_Meta", date(2024, 1, 1), 11.0), ("432", "Selic_Meta", date(2026, 1, 1), 14.0),
            ("432", "Selic_Meta", date(2026, 6, 1), 13.75)]
    painel = montar_painel(rows)
    assert painel["cartoes"]["selic"]["mini"] == [14.0, 13.75]
    assert painel["regimes"]["corte"] == 6.0
