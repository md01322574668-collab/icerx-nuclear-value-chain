# Data contract

[U.S. EIA Monthly Energy Review Table 7.2a](https://www.eia.gov/totalenergy/data/browser/?tbl=T07.02A)
is an official public machine-readable data source. The project retrieves the
CSV from that table on demand. It uses
`NUETPUS` (civilian nuclear net generation) and `ELETPUS` (all-source net
generation, all sectors), both in million kWh. Divide by 1,000 for TWh.

The monthly denominator must be positive. Missing series points are not
interpolated. National annual totals are sums of 12 joined monthly values;
partial years are excluded and rounding may differ slightly from separately
published annual EIA totals. The share is computed from totals, not by
averaging monthly percentage shares. Rolling 12-month windows and YTD periods
likewise require all their paired months before totals are calculated. For each observed period the YoY
calculation compares exactly the previous year's equivalent period, and any
unavailable comparison produces null. Preliminary values may be revised; the
tool preserves per-report SHA-256 checksums and available Last-Modified metadata
but does not act as a historical snapshot service.

## Frozen edition

The optional no-key bundle contains only the two joined U.S. monthly series
listed above. The package validates both the reduced CSV's SHA-256 and row
structure before use. It reports acquisition time, the upstream HTTP
Last-Modified header if supplied, and the independent SHA-256 fingerprint of
the full upstream response. The upstream fingerprint is separate from the
reduced CSV included in this repository; the upstream bytes are not embedded.
The reported range is the extent of joined records, not the full-source range.

EIA's [Copyrights and Reuse](https://www.eia.gov/about/copyrights_reuse.php)
permits redistribution of its public-domain data with source attribution.
The EIA logo is not used. The repository's MITNC-1.0 license applies to project code,
not to the agency or any external data terms.

The service deliberately uses nationwide public grid statistics only.
No facilities, fuel, plant operating details, site inputs, or security data
are collected, computed, or returned. Fixture rows in unit tests are invented
solely to test validation and arithmetic.
