# Data contract

[U.S. EIA Monthly Energy Review Table 7.2a](https://www.eia.gov/totalenergy/data/browser/?tbl=T07.02A)
is an official public machine-readable data source. The project retrieves the
CSV from that table on demand; it does not commit an EIA dataset. It uses
`NUETPUS` (civilian nuclear net generation) and `ELETPUS` (all-source net
generation, all sectors), both in million kWh. Divide by 1,000 for TWh.

The monthly denominator must be positive. Missing series points are not
interpolated. National annual totals are sums of 12 joined monthly values;
partial years are excluded and rounding may differ slightly from separately
published annual EIA totals. The share is computed from totals, not by
averaging monthly percentage shares. For each observed period the YoY
calculation compares exactly the previous year's equivalent period, and any
unavailable comparison produces null. Preliminary values may be revised; the
tool preserves per-report SHA-256 checksums and available Last-Modified metadata
but does not act as a historical snapshot service.

The service deliberately uses nationwide public grid statistics only.
No facilities, fuel, plant operating details, site inputs, or security data
are collected, computed, or returned. Fixture rows in unit tests are invented
solely to test validation and arithmetic.
