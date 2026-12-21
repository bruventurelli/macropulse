from pathlib import Path

from ingest import regime_reading, run_ingest


def test_ingest_and_regime(tmp_path: Path):
    db_file = tmp_path / "test_macro.db"
    status = run_ingest(str(db_file))
    assert set(status.keys()) == {"Selic_Meta", "IPCA_Mensal", "USD_BRL"}
    assert db_file.exists()

    reading = regime_reading(selic_pct=14.0, ipca_12m_pct=4.5)
    assert "9.50" in reading["real_rate_approx"]