import csv
import gzip
import io
import logging
import re
import zipfile
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)
NSE_REPORTS_URL = "https://www.nseindia.com/all-reports"
NSE_DATA_POLICY_URL = "https://www.nseindia.com/static/market-data/nse-data-policy"
REQUEST_TIMEOUT_SECONDS = 30
ALLOWED_REPORT_HOSTS = {"www.nseindia.com", "nsearchives.nseindia.com"}


class ReferenceSyncError(RuntimeError):
    pass


def _normalized_key(value):
    return re.sub(r"[^A-Z0-9]", "", (value or "").strip().upper())


def _field(row, names):
    values = {_normalized_key(key): value for key, value in row.items()}
    for name in names:
        value = values.get(_normalized_key(name))
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def extract_nse_report_links(html):
    soup = BeautifulSoup(html, "html.parser")
    links = {}
    for anchor in soup.find_all("a", href=True):
        report_row = anchor.find_parent(["tr", "li"])
        context = " ".join(
            part.get_text(" ", strip=True)
            for part in (anchor, report_row)
            if part is not None
        )
        href = urljoin(NSE_REPORTS_URL, anchor["href"])
        hostname = urlparse(href).hostname
        if hostname not in ALLOWED_REPORT_HOSTS:
            continue
        description = f"{context} {href}".casefold()
        if "security" in description and "master" in description:
            links.setdefault("security_master", href)
        if "bhavcopy" in description and ("udiff" in description or "common" in description):
            links.setdefault("bhavcopy", href)
    return links


def _download(url, session):
    response = session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.content


def _csv_text(content):
    if zipfile.is_zipfile(io.BytesIO(content)):
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            candidates = [
                name for name in archive.namelist()
                if name.casefold().endswith(".csv")
            ]
            if not candidates:
                raise ReferenceSyncError("NSE archive does not contain a CSV report.")
            content = archive.read(candidates[0])
    elif content.startswith(b"\x1f\x8b"):
        content = gzip.decompress(content)
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ReferenceSyncError("NSE report is not valid UTF-8 CSV.") from error


def _read_records(content):
    csv_text = _csv_text(content)
    first_line = csv_text.splitlines()[0] if csv_text.splitlines() else ""
    delimiter = "|" if first_line.count("|") > first_line.count(",") else ","
    reader = csv.DictReader(io.StringIO(csv_text), delimiter=delimiter)
    if not reader.fieldnames:
        raise ReferenceSyncError("NSE CSV report is missing its header.")
    return list(reader)


def _parse_number(value):
    if value is None:
        return None
    try:
        number = float(str(value).replace(",", "").strip())
    except ValueError:
        return None
    return number if number > 0 else None


def _parse_date(value):
    if value:
        normalized = re.sub(r"[^0-9]", "", value)
        for date_format in ("%Y%m%d", "%d%m%Y"):
            try:
                return datetime.strptime(normalized, date_format)
            except ValueError:
                continue
    return None


def parse_nse_reports(security_master_records, bhavcopy_records):
    """Normalize documented report fields; unknown/missing values remain unset."""
    instruments = {}
    for row in security_master_records:
        symbol = (_field(row, ("TckrSymb", "Symbol")) or "").upper()
        if not symbol:
            continue
        record = instruments.setdefault(symbol, {})
        record["name"] = _field(
            row,
            ("SctyNm", "Security Name", "Company Name", "Name"),
        )
        record["isin"] = _field(row, ("ISIN", "ISIN Number", "ISINNum"))
        record["series"] = _field(row, ("SctySrs", "Series"))
        record["sector"] = _field(row, ("Industry", "Sector"))
        record["status"] = _field(row, ("SctySts", "Security Status", "Status"))

    for row in bhavcopy_records:
        symbol = (_field(row, ("TckrSymb", "Symbol")) or "").upper()
        series = _field(row, ("SctySrs", "Series"))
        close = _parse_number(_field(row, ("ClsPric", "Close Price")))
        if not symbol or not close or (series and series.upper() != "EQ"):
            continue
        record = instruments.setdefault(symbol, {})
        record["reference_close"] = close
        record["reference_close_at"] = _parse_date(
            _field(row, ("TradDt", "BizDt", "Trade Date"))
        )
    return instruments


def _load_nse_reports(session=None):
    client = session or requests.Session()
    client.headers.update({
        "User-Agent": "Bearly Trading market engine",
        "Referer": NSE_REPORTS_URL,
    })
    page = client.get(NSE_REPORTS_URL, timeout=REQUEST_TIMEOUT_SECONDS)
    page.raise_for_status()
    links = extract_nse_report_links(page.text)
    missing = {"security_master", "bhavcopy"} - links.keys()
    if missing:
        raise ReferenceSyncError(
            "The NSE reports page did not expose required reports: "
            + ", ".join(sorted(missing))
        )
    return (
        _read_records(_download(links["security_master"], client)),
        _read_records(_download(links["bhavcopy"], client)),
    )


def _is_tradable(status):
    if not status:
        return None
    normalized = status.strip().upper()
    if normalized in {"A", "ACTIVE"}:
        return True
    if normalized in {"S", "SUSPENDED", "I", "INACTIVE", "DELISTED"}:
        return False
    return None


def sync_nse_reference_data(session_factory, now=None, settings=None, report_loader=None):
    if settings is None:
        from market_engine.app.config import load_settings

        settings = load_settings()
    if not settings.reference_sync_enabled:
        return {"enabled": False, "updated": 0}

    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    loader = report_loader or _load_nse_reports
    security_records, bhavcopy_records = loader()
    imported = parse_nse_reports(security_records, bhavcopy_records)

    from market_engine.app.database import models

    session = session_factory()
    updated = 0
    skipped = 0
    try:
        for symbol, values in imported.items():
            instrument = session.get(models.MarketInstrument, symbol)
            if instrument is None:
                skipped += 1
                continue
            changed = False
            for field, column in (
                ("name", "name"),
                ("isin", "isin"),
                ("series", "series"),
                ("sector", "sector"),
            ):
                value = values.get(field)
                if value:
                    setattr(instrument, column, value)
                    changed = True
            status = values.get("status")
            if status:
                instrument.reference_status = status
                eligibility = _is_tradable(status)
                if eligibility is not None:
                    instrument.trading_eligible = eligibility
                changed = True
            close = values.get("reference_close")
            close_at = values.get("reference_close_at")
            if close is not None and close_at is not None:
                instrument.reference_close = close
                instrument.reference_close_at = close_at
                changed = True
            if changed:
                instrument.reference_updated_at = now
                updated += 1

        state = session.get(models.MarketState, 1)
        if state is None:
            state = models.MarketState(id=1, regime="neutral", updated_at=now)
            session.add(state)
        state.reference_sync_last_at = now
        state.reference_sync_last_attempt_at = now
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    if skipped:
        logger.warning("Skipped %s NSE instruments absent from the existing universe.", skipped)
    logger.info(
        "NSE reference sync updated %s existing instruments; missing reference market "
        "capitalisation and shares outstanding were left unchanged.",
        updated,
    )
    return {"enabled": True, "updated": updated, "skipped": skipped}
