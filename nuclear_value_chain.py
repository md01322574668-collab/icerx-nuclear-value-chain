"""Command-line entry point for the national U.S. generation monitor."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from eia_provider import EIAProvider, SourceUnavailable, default_cache, parse
from nuclear_service import Observation, Query, run_query


def aggregate(data: bytes, months: int) -> list[dict]:
    """Compatibility helper for earlier consumers of the original CLI."""
    observations = run_query(parse(data, "snapshot"), Query(limit=months)).observations
    return [{"month": r.period, "nuclear_twh": r.nuclear_twh, "total_twh": r.total_twh,
             "nuclear_share_pct": r.nuclear_share_pct, "nuclear_yoy_pct": r.nuclear_yoy_pct}
            for r in observations]


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze U.S. national nuclear net generation (EIA).")
    periods = parser.add_mutually_exclusive_group()
    periods.add_argument("--months", type=int, metavar="N", help="up to N joined monthly observations")
    periods.add_argument("--years", type=int, metavar="N", help="up to N complete annual observations")
    periods.add_argument("--ytd", type=int, metavar="N", help="compare up to N years over matching months")
    periods.add_argument("--rolling12", type=int, metavar="N", help="up to N trailing 12-month windows")
    parser.add_argument("--through-month", type=int, metavar="1-12",
                        help="include January through this month in each --ytd year")
    parser.add_argument("--start", metavar="YYYY-MM")
    parser.add_argument("--end", metavar="YYYY-MM")
    parser.add_argument("--json", action="store_true", help="write structured JSON with provenance")
    parser.add_argument("--cache", type=Path, default=default_cache())
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--frozen", action="store_true", help="use the bundled official edition without network")
    mode.add_argument("--offline", action="store_true", help="read cache without network or expiry")
    mode.add_argument("--refresh", action="store_true", help="force source revalidation")
    mode.add_argument("--snapshot", type=Path, help="read a trusted local copy of EIA's CSV; no network")
    args = parser.parse_args()
    try:
        if args.ytd is not None:
            grain, limit = "ytd", args.ytd
        elif args.rolling12 is not None:
            grain, limit = "rolling12", args.rolling12
        elif args.years is not None:
            grain, limit = "annual", args.years
        else:
            grain, limit = "monthly", args.months
        query = Query(grain=grain, limit=limit if limit is not None else 12,
                      start=args.start, end=args.end, through_month=args.through_month)
        if args.frozen:
            from nuclear_desk import FrozenReport, frozen_edition
            edition, bundle = frozen_edition()
            report = FrozenReport(**run_query(edition, query).model_dump(), bundle=bundle)
        else:
            edition = EIAProvider(args.cache).get(offline=args.offline, refresh=args.refresh,
                                                snapshot=args.snapshot)
            report = run_query(edition, query)
    except (OSError, ValueError, SourceUnavailable) as exc:
        parser.exit(2, f"nuclear-value-chain: {exc}\n")
    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        print(f"source: {report.source.model_dump_json()}", file=sys.stderr)
        if args.frozen:
            print(f"bundle: {bundle.model_dump_json()}", file=sys.stderr)
        out = csv.DictWriter(sys.stdout, fieldnames=list(Observation.model_fields))
        out.writeheader()
        out.writerows(o.model_dump() for o in report.observations)


if __name__ == "__main__":
    main()
