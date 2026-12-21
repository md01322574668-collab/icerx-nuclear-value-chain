from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest

from eia_provider import parse
from nuclear_api import create_app
from nuclear_desk import ASSETS, decode_bundle, frozen_edition
from nuclear_service import Query, run_query
from scripts.freeze_edition import bundle_document
from test_service import DATA, UNIT


def test_frozen_offline_despite_live_failure():
    class Unreachable:
        def get(self):
            pytest.fail("bundled report must not call the network provider")

    with TestClient(create_app(Unreachable())) as client:
        root = client.get("/")
        assert root.status_code == 200 and "U.S. nuclear generation" in root.text
        assert "connect-src 'self'" in root.headers["content-security-policy"]
        for name in ("desk.css", "desk.js"):
            assert client.get(f"/desk/assets/{name}").status_code == 200
        res = client.get("/v1/frozen/generation?grain=ytd&limit=3")
        assert res.status_code == 200
        report = res.json()
        assert report["source"]["mode"] == "frozen"
        assert len(report["observations"]) == 3
        assert report["source"]["sha256"] == report["bundle"]["bundle_sha256"]
        assert report["source"]["fetched_at"] == report["bundle"]["acquired_at"]
        assert report["source"]["joined_months"] >= 24
        assert client.get("/v1/frozen/generation?grain=annual&through_month=4").status_code == 422


def test_bundled_edition_integrity():
    text = (ASSETS / "eia-edition.json").read_text()
    edition, meta = decode_bundle(text)
    original = json.loads(text)
    assert hashlib.sha256(original["csv"].encode()).hexdigest() == meta.bundle_sha256
    assert edition.mode == "frozen"
    without_line = original["csv"].splitlines(keepends=True)
    original["csv"] = "".join(without_line[:-2])
    with pytest.raises(ValueError, match="checksum"):
        decode_bundle(json.dumps(original))


def test_frozen_subset_producer_preserves_values():
    doc = bundle_document(DATA, datetime(2025, 12, 1, tzinfo=timezone.utc), None, 24)
    edition, meta = decode_bundle(doc)
    expected = parse(DATA, "snapshot")
    assert meta.upstream_sha256 == expected.digest
    assert edition.joined == expected.joined[-24:]
    assert all(value == expected.values[key] for key, value in edition.values.items())


def test_rolling_uses_complete_windows_and_earlier_comparators():
    edition = parse(DATA, "snapshot")
    report = run_query(edition, Query(grain="rolling12", start="2024-01", end="2024-12"))
    assert len(report.observations) == 1
    row = report.observations[0]
    assert (row.period, row.months_in_period, row.nuclear_twh) == ("2024-12", 12, 720.0)
    assert row.nuclear_yoy_pct == 20
    broken = parse(DATA.replace(f"ELETPUS,202406,300000,{UNIT}\n".encode(), b""), "snapshot")
    rows = run_query(broken, Query(grain="rolling12", limit=120)).observations
    assert "2024-06" not in [r.period for r in rows]
    june_2025 = next((r for r in rows if r.period == "2025-06"), None)
    assert june_2025 is not None and june_2025.nuclear_yoy_pct is None


def test_cli_frozen(tmp_path):
    root = Path(__file__).resolve().parent
    result = subprocess.run([sys.executable, "-m", "nuclear_value_chain", "--frozen",
                             "--rolling12", "2", "--json", "--cache", str(tmp_path / "not-created")],
                            cwd=root, capture_output=True, text=True, check=True)
    parsed = json.loads(result.stdout)
    assert parsed["grain"] == "rolling12"
    assert len(parsed["observations"]) == 2
    assert parsed["source"]["mode"] == "frozen"
    assert parsed["bundle"]["bundle_sha256"] == frozen_edition()[1].bundle_sha256
    assert not (tmp_path / "not-created").exists()
