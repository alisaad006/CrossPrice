"""CrossPrice API: read-only JSON over the Gold serving tables.

Run (Docker):  docker compose up -d --build api      -> http://localhost:8000/api/docs
Run (local):   uvicorn api.main:app --reload --port 8000   (TRINO_HOST=localhost TRINO_PORT=8085)
Endpoints and response shapes: docs/api_contract.md
"""
import logging

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Path, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.config import Settings
from api.db import cached, trino_query
from api.repository import GoldRepository

log = logging.getLogger("crossprice.api")
KEY = Path(..., pattern=r"^[0-9a-f]{16}$", description="product_key (16 hex characters)")


class DataSourceError(Exception):
    """Trino or the Gold tables could not be reached."""


def create_app(repo: GoldRepository | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    if repo is None:
        repo = GoldRepository(cached(trino_query(settings), settings.cache_seconds))

    app = FastAPI(title="CrossPrice API", version="1.0.0",
                  description="iPhone prices from Amazon.eg and Noon, compared.",
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET"],
                       allow_headers=["*"])

    @app.exception_handler(DataSourceError)
    async def _source_down(_, exc):
        return JSONResponse(status_code=503, content={"detail": "Prices are temporarily unavailable."})

    def get_repo() -> GoldRepository:
        return repo

    def safe(call, *args):
        try:
            return call(*args)
        except HTTPException:
            raise
        except Exception as exc:  # Trino down, table missing, network
            log.exception("data source error")
            raise DataSourceError() from exc

    r = APIRouter(prefix="/api")

    @r.get("/health")
    def health(rp: GoldRepository = Depends(get_repo)):
        try:
            latest = rp.latest_date()
        except Exception:
            log.exception("health check failed")
            return JSONResponse(status_code=503, content={"status": "down"})
        return {"status": "ok", "latest_date": latest}

    @r.get("/offers")
    def offers(rp: GoldRepository = Depends(get_repo)):
        """Cheapest offer per product per store on Gold's latest day."""
        return safe(rp.offers)

    @r.get("/products")
    def products(on_both_stores: bool | None = Query(None, description="true: only products both stores sell"),
                 rp: GoldRepository = Depends(get_repo)):
        return safe(rp.products, on_both_stores)

    @r.get("/products/{product_key}")
    def product(product_key: str = KEY, rp: GoldRepository = Depends(get_repo)):
        found = safe(rp.product, product_key)
        if found is None:
            raise HTTPException(status_code=404, detail="Product not found.")
        return found

    @r.get("/products/{product_key}/history")
    def history(product_key: str = KEY, days: int = Query(30, ge=1, le=365),
                rp: GoldRepository = Depends(get_repo)):
        return safe(rp.history, product_key, days)

    @r.get("/comparison")
    def comparison(limit: int = Query(50, ge=1, le=500), rp: GoldRepository = Depends(get_repo)):
        """Products sold by both stores, biggest saving first."""
        return safe(rp.comparison, limit)

    app.include_router(r)
    return app


app = create_app()
