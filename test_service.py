from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from eia_provider import EIAProvider, SourceUnavailable, parse
from nuclear_api import create_app
from nuclear_service import Query, run_query

HEADER = "MSN,YYYYMM,Value,Unit\n"
UNIT = "Million Kilowatthours"
# Synthetic rows to test logic and gaps. Production always defaults to the EIA CSV.
DATA = (HEADER + "".join(
    f"NUETPUS,{y}{m:02d},{n},{UNIT}\nELETPUS,{y}{m:02d},{t},{UNIT}\n"
    for y, months, n, t in ((2023, 12, 50000, 300000), (2024, 12, 60000, 300000),
                             (2025, 11, 70000, 310000))
    for m in range(1, months + 1))).encode()


def test_annual_excludes_partial_year_and_uses_totals():
    rows = run_query(parse(DATA, "snapshot"), Query(grain="annual")).observations
    assert [r.period for r in rows] == ["2023", "2024"]
    assert rows[1].nuclear_twh == 720
    assert rows[1].nuclear_yoy_pct == 20
    assert rows[1].share_yoy_percentage_points == 3.333


def test_window_can_be_empty_and_uses_unfiltered_previous_year():
    edition = parse(DATA, "snapshot")
    assert not run_query(edition, Query(start="2026-01")).observations
    row = run_query(edition, Query(start="2024-08", end="2024-08")).observations[0]
    assert row.period == "2024-08" and row.nuclear_yoy_pct == 20


def test_impossible_total_rejected():
    with pytest.raises(ValueError, match="exceeding total"):
        parse(DATA + f"NUETPUS,202512,100,{UNIT}\nELETPUS,202512,99,{UNIT}\n".encode(), "snapshot")


def test_cache_refresh_fail_stale_and_offline(tmp_path):
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    ok = True
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=DATA if ok else b"<broken>",
                              headers={"Last-Modified": "Thu, 01 Jan 2026 00:00:00 GMT"})

    p = EIAProvider(tmp_path / "cache.sqlite", transport=httpx.MockTransport(handler), now=lambda: now)
    first = p.get()
    assert first.mode == "live" and first.last_modified and first.fetched_at == now
    assert p.get().mode == "cache" and calls == 1
    now += timedelta(hours=8)
    ok = False
    stale = p.get()
    assert stale.mode == "stale-cache" and stale.digest == first.digest
    now += timedelta(days=8)
    with pytest.raises(SourceUnavailable):
        p.get()
    assert p.get(offline=True).mode == "offline-cache"
    assert calls == 3


def test_api_smoke_and_documented_errors(tmp_path):
    p = EIAProvider(tmp_path / "cache.sqlite", transport=httpx.MockTransport(
        lambda _: httpx.Response(200, content=DATA)))
    with TestClient(create_app(p)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        data = client.get("/v1/generation", params={"grain": "annual", "limit": 1})
        assert data.status_code == 200 and data.json()["observations"][0]["period"] == "2024"
        assert client.get("/v1/generation?limit=601").status_code == 422
        assert client.get("/v1/generation?start=2024-12&end=2024-01").status_code == 422
        assert client.get("/v1/generation?bad=field").status_code == 422
        assert "/v1/generation" in client.get("/openapi.json").json()["paths"]


def test_api_source_outage_is_503(tmp_path):
    p = EIAProvider(tmp_path / "empty.sqlite", transport=httpx.MockTransport(
        lambda _: httpx.Response(503)))
    with TestClient(create_app(p)) as client:
        assert client.get("/v1/generation").status_code == 503
