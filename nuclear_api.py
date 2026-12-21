"""ASGI API: uvicorn nuclear_api:app --host 127.0.0.1"""
import logging
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi import Query as QueryParams
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from eia_provider import EIAProvider, SourceUnavailable, default_cache
from nuclear_desk import ASSETS, DESK_ROOT, FrozenReport, frozen_edition
from nuclear_service import GenerationReport, Query, run_query

logger = logging.getLogger(__name__)
DESK_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
                               "connect-src 'self'; img-src 'self' data:; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


def create_app(provider: EIAProvider | None = None) -> FastAPI:
    provider = provider or EIAProvider(default_cache())
    app = FastAPI(
        title="icerx U.S. Nuclear Generation Monitor", version="1.2.0",
        description="National U.S. civilian net generation drawn from EIA MER Table 7.2a.",
    )
    app.mount("/desk/assets", StaticFiles(directory=ASSETS), name="desk-assets")

    @app.get("/", include_in_schema=False)
    def desk() -> FileResponse:
        return FileResponse(DESK_ROOT / "index.html", headers=DESK_HEADERS, media_type="text/html")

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

    @app.get("/v1/frozen/generation", response_model=FrozenReport,
             description="Pinned EIA edition shipped with the package; never calls upstream.",
             responses={503: {"description": "Packaged edition cannot be validated"}})
    def frozen_generation(query: Annotated[Query, QueryParams()]) -> FrozenReport:
        try:
            edition, metadata = frozen_edition()
        except (OSError, ValueError) as exc:
            logger.error("Cannot validate packaged EIA data: %s", exc)
            raise HTTPException(503, "Packaged EIA edition unavailable or invalid.") from exc
        return FrozenReport(**run_query(edition, query).model_dump(), bundle=metadata)

    return app


app = create_app()
