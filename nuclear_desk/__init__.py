"""Local research desk and a verified edition of national EIA statistics."""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

from eia_provider import Edition, parse
from nuclear_service import GenerationReport

DESK_ROOT = Path(__file__).resolve().parent
ASSETS = DESK_ROOT / "assets"


class Bundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1]
    acquired_at: datetime
    upstream_last_modified: StrictStr | None
    upstream_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    bundle_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    @field_validator("acquired_at")
    @classmethod
    def requires_tz(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("acquired_at must carry a UTC offset")
        return value


class FrozenReport(GenerationReport):
    bundle: Bundle


def decode_bundle(document: str) -> tuple[Edition, Bundle]:
    payload = json.loads(document)
    if not isinstance(payload, dict):
        raise ValueError("frozen edition must be an object")
    raw = payload.pop("csv", None)
    if not isinstance(raw, str):
        raise ValueError("frozen edition is missing its CSV")
    meta = Bundle.model_validate(payload)
    edition = parse(raw.encode("utf-8"), "frozen", meta.acquired_at,
                    meta.upstream_last_modified)
    if edition.digest != meta.bundle_sha256:
        raise ValueError("frozen edition checksum does not match its data")
    # Require equal start/end for both series. Unpaired months must not be
    # served in a curated bundle even if the live upstream can contain them.
    if len(edition.values) != 2 * len(edition.joined):
        raise ValueError("frozen edition contains mismatched months")
    return edition, meta


@lru_cache(maxsize=1)
def frozen_edition() -> tuple[Edition, Bundle]:
    return decode_bundle((ASSETS / "eia-edition.json").read_text(encoding="utf-8"))
