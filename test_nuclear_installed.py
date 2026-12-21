"""Exercise wheel files from a fresh directory in the existing Verify matrix."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


def test_installed_nuclear_desk_includes_offline_data_and_assets(tmp_path):
    if os.environ.get("GITHUB_ACTIONS") != "true" and os.environ.get("ICERX_CHECK_WHEEL") != "1":
        pytest.skip("Requires a non-editable install; run with ICERX_CHECK_WHEEL=1")
    script = """
import sys
from pathlib import Path
from fastapi.testclient import TestClient
import nuclear_api
assert not Path(nuclear_api.__file__).resolve().is_relative_to(Path(sys.argv[1]).resolve())
with TestClient(nuclear_api.app) as client:
    home = client.get("/")
    assert home.status_code == 200
    assert 'Content-Security-Policy' in home.headers
    assert client.get("/desk/assets/desk.js").status_code == 200
    frozen = client.get("/v1/frozen/generation?grain=rolling12&limit=2")
    assert frozen.status_code == 200 and frozen.json()["source"]["mode"] == "frozen"
    assert len(frozen.json()["observations"]) == 2
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", script, str(Path(__file__).resolve().parent)],
        cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", timeout=25,
    )
    assert result.returncode == 0, result.stderr
