import os
from datetime import datetime

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from market_engine.app.config import EngineSettings, SimulationSettings
from market_engine.app.database import Base, models
from market_engine.app.data_sync.nse import (
    extract_nse_report_links,
    parse_nse_reports,
    sync_nse_reference_data,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


def test_report_discovery_uses_official_report_links_only():
    html = """
      <a href="https://nsearchives.nseindia.com/reports/security-master.csv">
        CM Security Master
      </a>
      <a href="/reports/udiff-bhavcopy.zip">CM UDiFF Common Bhavcopy</a>
      <a href="https://example.invalid/bhavcopy.zip">UDiFF Bhavcopy</a>
    """
    links = extract_nse_report_links(html)

    assert links == {
        "security_master": "https://nsearchives.nseindia.com/reports/security-master.csv",
        "bhavcopy": "https://www.nseindia.com/reports/udiff-bhavcopy.zip",
    }


def test_parser_extracts_only_present_reference_values():
    result = parse_nse_reports(
        [{
            "Symbol": "ABC",
            "Company Name": "Example Company",
            "ISIN Number": "INE000A01000",
            "Series": "EQ",
            "Status": "A",
        }],
        [{
            "TckrSymb": "ABC",
            "SctySrs": "EQ",
            "ClsPric": "125.50",
            "TradDt": "20261214",
        }],
    )

    assert result["ABC"] == {
        "name": "Example Company",
        "isin": "INE000A01000",
        "series": "EQ",
        "sector": None,
        "status": "A",
        "reference_close": 125.5,
        "reference_close_at": datetime(2026, 12, 14),
    }


def test_missing_or_invalid_close_data_is_not_fabricated():
    result = parse_nse_reports(
        [{"Symbol": "ABC", "ISIN Number": "INE000A01000"}],
        [{"TckrSymb": "ABC", "ClsPric": "not-a-price"}],
    )

    assert result["ABC"].get("reference_close") is None
    assert result["ABC"].get("reference_close_at") is None


def test_disabled_sync_does_not_fetch_anything():
    def forbidden_loader():
        raise AssertionError("disabled sync must not access the provider")

    result = sync_nse_reference_data(
        lambda: None,
        settings=EngineSettings(SimulationSettings(), reference_sync_enabled=False),
        report_loader=forbidden_loader,
    )

    assert result == {"enabled": False, "updated": 0}


def test_sync_updates_reference_fields_without_overwriting_simulated_price():
    db_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(db_engine)
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    session = factory()
    session.add(models.MarketInstrument(
        symbol="ABC",
        name="Old Name",
        sector="Other",
        base_price=100,
        current_price=101,
        previous_close=99,
        trading_eligible=True,
    ))
    session.commit()
    session.close()
    report_loader = lambda: (
        [{
            "Symbol": "ABC",
            "Company Name": "Updated Name",
            "ISIN Number": "INE000A01000",
            "Series": "EQ",
            "Status": "A",
        }, {"Symbol": "MISSING", "Status": "A"}],
        [{
            "Symbol": "ABC",
            "Series": "EQ",
            "Close Price": "125.50",
            "Trade Date": "20261214",
        }],
    )

    try:
        result = sync_nse_reference_data(
            factory,
            now=datetime(2026, 12, 15),
            settings=EngineSettings(
                SimulationSettings(),
                reference_sync_enabled=True,
            ),
            report_loader=report_loader,
        )

        session = factory()
        try:
            instrument = session.get(models.MarketInstrument, "ABC")
            assert result == {"enabled": True, "updated": 1, "skipped": 1}
            assert instrument.name == "Updated Name"
            assert instrument.current_price == 101
            assert instrument.previous_close == 99
            assert instrument.reference_close == 125.5
            assert instrument.reference_market_cap is None
            assert instrument.shares_outstanding is None
            assert session.get(models.MarketInstrument, "MISSING") is None
        finally:
            session.close()
    finally:
        db_engine.dispose()
