from __future__ import annotations

from pathlib import Path

from sqlalchemy import Column, Date, Float, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class MacroSeries(Base):
    __tablename__ = "macro_series"

    id = Column(Integer, primary_key=True, autoincrement=True)
    series_code = Column(String(32), nullable=False)
    series_name = Column(String(64), nullable=False)
    ref_date = Column(Date, nullable=False)
    value = Column(Float, nullable=False)

    __table_args__ = (UniqueConstraint("series_code", "ref_date", name="uq_series_date"),)


def get_session(db_path: Path = Path("macropulse.db")):
    engine = create_engine(f"sqlite:///{db_path}", future=True)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, future=True)
    return SessionLocal()