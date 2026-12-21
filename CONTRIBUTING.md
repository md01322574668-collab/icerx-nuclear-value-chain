# Contributing

1. Set up a virtual environment and run `python -m pip install -e '.[test]'`.
2. Run `python -m pytest -q`. Tests must not depend on live EIA uptime.
3. To check current upstream behavior, run
   `nuclear-value-chain --months 2 --json --refresh --cache /tmp/nuclear-smoke.sqlite`.
4. Include a narrow reproduction, a source/table reference for data changes
   and an appropriate offline regression test. Do not commit response blobs,
   SQLite caches, user files, keys or proprietary data.

Maintain the separation between validation/cache (`eia_provider.py`), query
arithmetic (`nuclear_service.py`), and presentation (`nuclear_api.py`,
`nuclear_value_chain.py`). In reports, distinguish source release metadata
from retrieval time and percentage points from percent growth. Keep data at
the national aggregate level; do not propose facility-level or operational
data integrations.

## Release checklist

- Run the offline suite before opening a PR. CI tests the declared Python
  versions on Linux plus Python 3.12 on Windows.
- Build the source distribution and wheel with `python -m build`.
  Install the wheel in a clean environment and run `nuclear-value-chain --help`
  outside the checkout. CI checks this on Linux and Windows.
- When source handling changes, use the manual **Verify** workflow to check
  the live public source. Do not make pull-request checks depend on that service.
- Update CHANGELOG.md for user-visible changes. Keep data units and CLI/API
  compatibility within the current major version.
