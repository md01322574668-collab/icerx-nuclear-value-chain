# icerx · U.S. Nuclear Generation Desk | 美国民用核能发电与核电数据研究

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

A no-key local research desk, installable CLI, and FastAPI service for comparing U.S.
national civilian nuclear **net generation** with all-sector electricity generation.
Start with a real, pinned EIA edition without an internet connection after install,
or explicitly request the latest available data. Results distinguish output from
share, avoid comparing a partial year with a complete year, and carry source provenance.

[简体中文](docs/README.zh-CN.md) · [Data contract](DATA.md) · [Contributing](CONTRIBUTING.md)

![Actual no-key research desk showing a frozen EIA edition, trailing-12-month chart, exact values and edition fingerprints](docs/assets/desk-frozen.png)

## Install and use

Linux, Python 3.11–3.13. From the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install .
uvicorn nuclear_api:app --host 127.0.0.1 --port 8000
# Open http://127.0.0.1:8000/ to use the bundled edition.
```

In a second terminal with the environment active, use the same research queries via CLI or API:

```sh
nuclear-value-chain --frozen --ytd 3 --json
nuclear-value-chain --frozen --rolling12 6
nuclear-value-chain --years 5 --json
nuclear-value-chain --ytd 3 --through-month 8 --json
nuclear-value-chain --start 2024-01 --end 2024-12 --months 12 > nuclear-2024.csv
curl --fail-with-body 'http://127.0.0.1:8000/v1/frozen/generation?grain=rolling12&limit=6'
curl --fail-with-body 'http://127.0.0.1:8000/v1/generation?grain=annual&limit=5'
```

The CLI still runs with `python -m nuclear_value_chain` after installing
dependencies. JSON embeds provenance; in CSV mode stdout is pure CSV and
provenance goes to stderr. Exit 2 means rejected input or unavailable data.
The API provides interactive documentation at `/docs` and a schema at
`/openapi.json`. The desk starts on the bundled edition; “Request latest from EIA”
may return a recent or last-known-good cache and shows the actual mode. Export
CSV to analyze rows, or JSON to keep the full source metadata.
`/health` checks the service process, not the upstream.
Invalid queries return 422. If data are unavailable without a usable cache, the
generation endpoint returns 503. A valid date range with no data returns an
empty result and provenance.

## Real application: fixed-window electricity-mix monitoring

Use `--years 5 --start 2021-01 --end 2025-12` to assemble five comparable calendar
years for a grid or sector report. Output separates generation (TWh), share
(percent of all-sector output), year-over-year generation (percent), and change
in share (percentage points). Selecting a period does not drop out-of-range
historical values needed for a year-over-year comparison.

In the edition checked December 20, 2026, annual U.S. civilian nuclear net
generation rose from 781.865 TWh in 2024 to 784.781 TWh in 2025, while its
share of all-sector generation fell from 18.146% to 17.717%. The divergence
is why this tool reports the numerator, denominator, and share separately.
EIA can subsequently revise these values.

For equivalent automatic collection use an HTTP GET to `/v1/generation` with
`grain=annual&limit=5&start=2021-01&end=2025-12` and store the returned source
hash next to your output. A change to a prior year on a new source hash is a
candidate revision, not evidence of an operational or causal event.

## Compare a partial year with like periods

Use `--ytd 3` (API: `grain=ytd&limit=3`) to compare January through the same
month in each year. The default cutoff is the month of the latest joined EIA
observation or the `--end` month if that boundary is earlier. Pass
`--through-month 8` (API: `through_month=8`) to pin an August cutoff irrespective
of later data releases. Every row requires all months from January through
the cutoff. An incomplete year is omitted; if the preceding comparable year
is incomplete, the year-over-year fields are null. In YTD output,
`period` identifies the inclusive end month, and `months_in_period` is the
number of months summed. A date range must contain a row's entire reporting
period, just as for annual output.

## Rolling comparisons

Use `--rolling12 6` (API: `grain=rolling12&limit=6`) for the six most recent
complete trailing-12-month periods. Each row's period identifies its end month.
The year-over-year comparator is the complete trailing period ending exactly
12 months earlier. Windows missing any constituent month are omitted, not
interpolated; missing comparators give null. Use rolling windows to smooth
seasonality, not as independent samples or predictors. A date filter must
contain the entire window to include its row.

## Provenance and offline operation

- Upstream: [EIA Monthly Energy Review 7.2a](https://www.eia.gov/totalenergy/data/browser/?tbl=T07.02A).
- The bundled edition packages the latest 120 paired months at acquisition
  time (2016-09 through 2026-08 in this edition). `--frozen` and
  `/v1/frozen/generation` never use the network or a disk cache. The bundled
  subset and the original EIA download have separate SHA-256 fingerprints.
  Resource files ship in the Python package; no Node build is required.
- Validated responses are replaced atomically in an SQLite cache. It is fresh
  for six hours by default and can be used for up to seven days when the
  upstream returns an error or invalid data. In that case the response is
  explicitly marked `stale-cache`. Use `--refresh` to check upstream immediately.
- `--offline` makes no network requests and can intentionally read an older
  validated edition regardless of age. The mode is `offline-cache`.
  `--snapshot path.csv` reads an archived EIA CSV without network or cache.
  Snapshots are labeled and not assigned a fabricated download time.
- Cache location: `$ICERX_NUCLEAR_CACHE`, otherwise
  `$XDG_CACHE_HOME/icerx/nuclear-v1.sqlite` or `~/.cache/icerx/nuclear-v1.sqlite`.
  Set `--cache /path/to/edition.sqlite` for an individual CLI invocation.
- This does not infer facility events, capacity factors, operating or security
  conditions, supply disruptions or market prices. See [DATA.md](DATA.md).

## Development

Maintainers can explicitly refresh the pinned edition with
`python -m scripts.freeze_edition` after installing the project from source.
Review the changed source date and hash before committing. This does not
publish anything.

See [CONTRIBUTING.md](CONTRIBUTING.md). Source adapter, analytics, HTTP routes
and CLI are separate modules. The package remains lightweight; no proprietary
runtime, background scheduler, telemetry, or paid API is required.

Maintainer: **Charlotte Taylor** · source code available under MITNC-1.0.

## License

Project-owned source and documentation distributed from this branch are
licensed under [MIT + No Claude (MITNC-1.0)](LICENSE)
(`LicenseRef-MITNC-1.0`), effective 2026-12-22. The
[official upstream text](https://github.com/the-shop/mitnc/blob/c60939f0d38bcd3368c16680de33d2cf96adb87a/LICENSE) is used unchanged except
for the existing copyright holder. This is a **source-available** license,
not an OSI-approved open-source license.

Previously distributed MIT-licensed versions retain their original terms and
rights; this change does not revoke those grants or alter old tags or release
artifacts. Third-party code, dependency notices, external data and their
applicable licenses or terms remain unchanged. See [DATA.md](DATA.md).
Independent users' choice of tools is governed by Section 2(c) of the
license; this is not a blanket prohibition on independent tool use.
