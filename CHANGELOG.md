# Changelog

## Unreleased

- Adopt MITNC-1.0 for project-owned work; preserve earlier MIT grants and third-party terms.

## v1.2.0

- Add a build-free, no-key national generation workbench for chart/table review,
  edition inspection and CSV/JSON exports. It opens on a checked EIA bundle.
- Add the offline `/v1/frozen/generation` endpoint and `--frozen` CLI option
  while keeping the existing on-demand EIA/cached API and CLI behavior.
- Add trailing-12-month totals and matched year-over-year comparisons.

## 1.1.0

- Compare national generation at the same year-to-date cutoff across years.
- Verify installed wheels on Linux and Windows, and run live-source smoke checks
  separately from normal push and PR checks.

## 1.0.0

- Initial public release of the CLI and API.
