"""ASGI API: uvicorn nuclear_api:app --host 127.0.0.1"""
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi import Query as QueryParams

from eia_provider import EIAProvider, SourceUnavailable, default_cache
from nuclear_service import GenerationReport, Query, run_query


def create_app(provider: EIAProvider | None = None) -> FastAPI:
    provider = provider or EIAProvider(default_cache())
    app = FastAPI(
        title="icerx U.S. Nuclear Generation Monitor", version="1.0.0",
        description="National U.S. civilian net generation drawn from EIA MER Table 7.2a.",
    )

    @app.get("/health", description="Process liveness only; does not fetch EIA data.")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/v1/generation", response_model=GenerationReport,
             responses={503: {"description": "EIA and usable cache unavailable"}})
    def generation(query: Annotated[Query, QueryParams()]) -> GenerationReport:
        try:
            edition = provider.get()
        except SourceUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return run_query(edition, query)

    return app


app = create_app()
