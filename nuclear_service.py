"""Typed national generation queries shared by the API and CLI."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from eia_provider import PAGE, URL, Edition


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    grain: Literal["monthly", "annual", "ytd", "rolling12"] = "monthly"
    limit: int = Field(12, ge=1, le=600)
    start: str | None = Field(None, pattern=r"^[1-9][0-9]{3}-(0[1-9]|1[0-2])$")
    end: str | None = Field(None, pattern=r"^[1-9][0-9]{3}-(0[1-9]|1[0-2])$")

    through_month: int | None = Field(None, ge=1, le=12)

    @model_validator(mode="after")
    def interval(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("start must not follow end")
        if self.through_month is not None and self.grain != "ytd":
            raise ValueError("through_month is valid only with grain=ytd")
        return self


class Provenance(BaseModel):
    table: str = PAGE
    source_url: str = URL
    mode: Literal["live", "cache", "stale-cache", "offline-cache", "snapshot", "frozen"]
    sha256: str
    fetched_at: datetime | None
    upstream_last_modified: str | None
    earliest_joined_month: str
    latest_joined_month: str
    joined_months: int


class Observation(BaseModel):
    period: str
    months_in_period: int = Field(ge=1, le=12)
    nuclear_twh: float = Field(ge=0)
    total_twh: float = Field(gt=0)
    nuclear_share_pct: float = Field(ge=0, le=100)
    nuclear_yoy_pct: float | None
    share_yoy_percentage_points: float | None


class GenerationReport(BaseModel):
    geography: Literal["United States"] = "United States"
    grain: Literal["monthly", "annual", "ytd", "rolling12"]
    source: Provenance
    observations: list[Observation]


def iso_month(stamp: str) -> str:
    return f"{stamp[:4]}-{stamp[4:]}"


def shift_month(stamp: str, delta: int) -> str:
    year, month = divmod(int(stamp[:4]) * 12 + int(stamp[4:]) - 1 + delta, 12)
    return f"{year:04d}{month + 1:02d}"


def observation(period: str, n: float, total: float, months: int,
                prior_n: float | None, prior_total: float | None) -> Observation:
    share = n / total * 100
    return Observation(
        period=period, months_in_period=months, nuclear_twh=round(n / 1000, 3),
        total_twh=round(total / 1000, 3), nuclear_share_pct=round(share, 3),
        nuclear_yoy_pct=round((n / prior_n - 1) * 100, 3) if prior_n else None,
        share_yoy_percentage_points=round(share - prior_n / prior_total * 100, 3)
        if prior_total and prior_n is not None else None,
    )


def run_query(edition: Edition, query: Query) -> GenerationReport:
    joined = edition.joined
    values = edition.values
    observed = {t: (values["NUETPUS", t], values["ELETPUS", t]) for t in joined}
    start = query.start.replace("-", "") if query.start else "000000"
    end = query.end.replace("-", "") if query.end else "999999"
    out = []
    if query.grain == "monthly":
        for stamp, (n, total) in observed.items():
            if start <= stamp <= end:
                prior = str(int(stamp) - 100)
                out.append(observation(iso_month(stamp), n, total, 1,
                                       values.get(("NUETPUS", prior)),
                                       observed.get(prior, (0, None))[1]))
    elif query.grain == "rolling12":
        buckets = {}
        for stamp in joined:
            months = [observed.get(shift_month(stamp, -offset)) for offset in range(12)]
            if all(m is not None for m in months):
                buckets[stamp] = (sum(m[0] for m in months if m),
                                  sum(m[1] for m in months if m))
        for stamp, (n, total) in buckets.items():
            if start <= shift_month(stamp, -11) and stamp <= end:
                prev_n, prev_total = buckets.get(shift_month(stamp, -12), (None, None))
                out.append(observation(iso_month(stamp), n, total, 12, prev_n, prev_total))
    else:
        # All years use the same calendar-month cutoff, so a partial current
        # year is never compared to a full prior year. Date filters constrain
        # returned periods, not the baseline needed for prior-year arithmetic.
        through = 12 if query.grain == "annual" else (
            query.through_month or int(min(end, joined[-1])[4:])
        )
        years: dict[str, tuple[float, float]] = {}
        for year in sorted({t[:4] for t in joined}):
            months = [observed.get(f"{year}{m:02d}") for m in range(1, through + 1)]
            if all(p is not None for p in months):
                years[year] = (sum(p[0] for p in months if p),
                               sum(p[1] for p in months if p))
        for year, (n, total) in years.items():
            if start <= f"{year}01" and f"{year}{through:02d}" <= end:
                prev_n, prev_total = years.get(str(int(year) - 1), (None, None))
                period = year if query.grain == "annual" else f"{year}-{through:02d}"
                out.append(observation(period, n, total, through, prev_n, prev_total))
    return GenerationReport(
        grain=query.grain,
        source=Provenance(mode=edition.mode, sha256=edition.digest,
                          fetched_at=edition.fetched_at,
                          upstream_last_modified=edition.last_modified,
                          earliest_joined_month=iso_month(joined[0]),
                          latest_joined_month=iso_month(joined[-1]), joined_months=len(joined)),
        observations=out[-query.limit:],
    )
