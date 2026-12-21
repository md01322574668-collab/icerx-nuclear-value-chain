#!/usr/bin/env python3
"""Build a bounded, reproducible national EIA monthly edition.

Requires installed project dependencies. Writes a tracked local file only;
printing provenance is not publishing. Run from the repository root:
    python -m scripts.freeze_edition
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import tempfile

from eia_provider import CAP, EIAProvider, UNIT, parse
from nuclear_desk import ASSETS, decode_bundle


def bundle_document(raw: bytes, when: datetime, last_modified: str | None,
                    months: int) -> str:
    edition = parse(raw, "live", when, last_modified)
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["MSN", "YYYYMM", "Value", "Unit"])
    for stamp in edition.joined[-months:]:
        for series in ("NUETPUS", "ELETPUS"):
            writer.writerow([series, stamp, str(edition.values[series, stamp]), UNIT])
    reduced = out.getvalue()
    return json.dumps({
        "schema_version": 1,
        "acquired_at": when.isoformat(),
        "upstream_last_modified": last_modified,
        "upstream_sha256": edition.digest,
        "bundle_sha256": hashlib.sha256(reduced.encode("utf-8")).hexdigest(),
        "csv": reduced,
    }, indent=2) + "\n"


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--months", type=int, default=120, choices=range(24, 241),
                     metavar="24-240")
    cli.add_argument("--output", type=Path, default=ASSETS / "eia-edition.json")
    args = cli.parse_args()
    # Snapshot acquisition is explicit, never executed by the research desk.
    fetcher = EIAProvider(Path(tempfile.gettempdir()) / "unused-eia-freeze-cache")
    raw, last_modified = fetcher._download()
    if len(raw) > CAP:
        cli.error("upstream resource exceeded the edition size limit")
    result = bundle_document(raw, datetime.now(timezone.utc), last_modified, args.months)
    edition, meta = decode_bundle(result)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=args.output.parent,
                                         prefix=".eia-edition-", delete=False) as handle:
            tmp = Path(handle.name)
            handle.write(result)
        tmp.replace(args.output)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    print(f"{edition.joined[0]}–{edition.joined[-1]}, {len(edition.joined)} paired months; "
          f"bundle SHA-256 {meta.bundle_sha256}")


if __name__ == "__main__":
    main()
