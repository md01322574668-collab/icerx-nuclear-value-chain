"""EIA 7.2a adapter, validation and a transactional last-known-good cache."""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import os
import sqlite3
import threading
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

URL = "https://www.eia.gov/totalenergy/data/browser/csv.php?tbl=T07.02A"
PAGE = "https://www.eia.gov/totalenergy/data/browser/?tbl=T07.02A"
CAP = 8 * 1024 * 1024
SERIES = {"NUETPUS", "ELETPUS"}
UNIT = "Million Kilowatthours"
MISSING = {"", "NA", "Not Available", "Not Applicable", "--"}
logger = logging.getLogger(__name__)


class SourceUnavailable(RuntimeError):
    """No acceptable source is available for this request."""


@dataclass(frozen=True)
class Edition:
    values: dict[tuple[str, str], float]
    mode: str
    digest: str
    fetched_at: datetime | None
    last_modified: str | None

    @property
    def joined(self) -> list[str]:
        return sorted(t for code, t in self.values
                      if code == "NUETPUS" and self.values.get(("ELETPUS", t), 0)
                      >= self.values[(code, t)] and self.values.get(("ELETPUS", t), 0) > 0)


def parse(data: bytes, mode: str, fetched_at: datetime | None = None,
          last_modified: str | None = None) -> Edition:
    import math

    if not 0 < len(data) <= CAP:
        raise ValueError("EIA source is empty or exceeds 8 MiB")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    if not {"MSN", "YYYYMM", "Value", "Unit"}.issubset(reader.fieldnames or []):
        raise ValueError("EIA CSV missing expected columns")
    values: dict[tuple[str, str], float] = {}
    for row in reader:
        code = row["MSN"]
        if code not in SERIES:
            continue
        stamp, raw = row["YYYYMM"], row["Value"]
        if stamp is None or raw is None:
            raise ValueError("EIA CSV contains truncated series row")
        if len(stamp) != 6 or not stamp.isascii() or not stamp.isdecimal():
            raise ValueError("EIA CSV contains invalid YYYYMM")
        if stamp[4:] == "13":  # Official annual rows; sum joined months ourselves.
            continue
        if not 1 <= int(stamp[4:]) <= 12 or not 1900 <= int(stamp[:4]) <= 9999:
            raise ValueError("EIA CSV contains invalid monthly timestamp")
        if raw.strip() in MISSING:
            continue
        value = float(raw)
        if row["Unit"] != UNIT or not math.isfinite(value) or value < 0:
            raise ValueError("Unexpected EIA generation value or unit")
        key = (code, stamp)
        if key in values:
            raise ValueError("Duplicate EIA observation")
        values[key] = value
    edition = Edition(values, mode, hashlib.sha256(data).hexdigest(),
                      fetched_at, last_modified)
    if not edition.joined:
        raise ValueError("No joined monthly nuclear and total observations")
    if any(values[("NUETPUS", t)] > values[("ELETPUS", t)] for code, t in values
           if code == "NUETPUS" and ("ELETPUS", t) in values):
        raise ValueError("EIA data has nuclear generation exceeding total generation")
    return edition


class EIAProvider:
    def __init__(self, cache: Path, *, ttl: timedelta = timedelta(hours=6),
                 stale_for: timedelta = timedelta(days=7), transport=None,
                 now=lambda: datetime.now(timezone.utc)) -> None:
        if not timedelta(0) <= ttl <= stale_for:
            raise ValueError("expected cache TTL between zero and max age")
        self.cache = cache
        self.ttl = ttl
        self.stale_for = stale_for
        self.transport = transport
        self.now = now
        self.lock = threading.Lock()

    def _stored(self, mode: str) -> Edition | None:
        if not self.cache.exists():
            return None
        try:
            with closing(sqlite3.connect(self.cache, timeout=3)) as sql, sql:
                row = sql.execute("SELECT payload, fetched, modified FROM edition "
                                  "WHERE id = 1 AND length(payload) BETWEEN 1 AND ?",
                                  (CAP,)).fetchone()
            if row is not None:
                when = datetime.fromisoformat(row[1])
                if when.utcoffset() is None:
                    raise ValueError("cache timestamp is missing a timezone")
                return parse(row[0], mode, when, row[2])
        except (OSError, sqlite3.Error, ValueError, TypeError):
            logger.warning("Ignoring unreadable or invalid EIA cache")
        return None

    def _store(self, data: bytes, edition: Edition) -> None:
        self.cache.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        assert edition.fetched_at is not None
        with closing(sqlite3.connect(self.cache, timeout=3)) as sql, sql:
            sql.execute("CREATE TABLE IF NOT EXISTS edition (id INTEGER PRIMARY KEY CHECK(id=1),"
                        "payload BLOB NOT NULL, fetched TEXT NOT NULL, modified TEXT)")
            sql.execute("INSERT INTO edition VALUES(1, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET "
                        "payload=excluded.payload,fetched=excluded.fetched,modified=excluded.modified "
                        "WHERE edition.fetched <= excluded.fetched",
                        (data, edition.fetched_at.isoformat(), edition.last_modified))

    def _download(self) -> tuple[bytes, str | None]:
        with httpx.Client(timeout=12, follow_redirects=False, transport=self.transport,
                          headers={"User-Agent": "icerx-nuclear-value-chain/1.0"}) as client:
            with client.stream("GET", URL) as response:
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes(chunk_size=65536):
                    body.extend(chunk)
                    if len(body) > CAP:
                        raise ValueError("EIA source exceeds 8 MiB")
                return bytes(body), response.headers.get("last-modified")

    def get(self, *, offline: bool = False, refresh: bool = False,
            snapshot: Path | None = None) -> Edition:
        if snapshot is not None:
            with snapshot.open("rb") as handle:
                return parse(handle.read(CAP + 1), "snapshot")
        with self.lock:
            stored = self._stored("offline-cache" if offline else "cache")
            age = self.now() - stored.fetched_at if stored and stored.fetched_at else None
            if offline:
                if stored is None:
                    raise SourceUnavailable("No valid offline cache. Refresh online or provide a snapshot.")
                return stored
            if stored and not refresh and age is not None and timedelta(0) <= age < self.ttl:
                return stored
            try:
                data, modified = self._download()
                fresh = parse(data, "live", self.now(), modified)
            except (httpx.HTTPError, ValueError, OSError) as exc:
                if stored and age is not None and timedelta(0) <= age <= self.stale_for:
                    logger.warning("EIA unavailable or invalid; serving last-known-good data")
                    return Edition(stored.values, "stale-cache", stored.digest,
                                   stored.fetched_at, stored.last_modified)
                raise SourceUnavailable("EIA unavailable or invalid, with no usable cache.") from exc
            try:
                self._store(data, fresh)
            except (OSError, sqlite3.Error):
                logger.warning("EIA download validated but could not update local cache")
            return fresh


def default_cache() -> Path:
    root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return Path(os.environ.get("ICERX_NUCLEAR_CACHE") or root / "icerx" / "nuclear-v1.sqlite")
