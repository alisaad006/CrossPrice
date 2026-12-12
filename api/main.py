"""CrossPrice API: read-only JSON over the Gold serving tables.

Run (Docker):  docker compose up -d --build api      -> http://localhost:8000/api/docs
Run (local):   uvicorn api.main:app --reload --port 8000   (TRINO_HOST=localhost TRINO_PORT=8085)
Live (Vercel): DATA_BACKEND=postgres + DATABASE_URL (Supabase), deployed by scripts/deploy_web.ps1
Endpoints and response shapes: docs/api_contract.md
"""
import logging

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.config import Settings
from api.db import cached, make_query
from api.repository import GoldRepository
from api.assistant import vocab as assistant_vocab

log = logging.getLogger("crossprice.api")
CATEGORIES = ("mobiles", "laptops")
KEY = Path(..., pattern=r"^[0-9a-f]{16}$", description="product_key (16 hex characters)")


class UTF8JSON(JSONResponse):
    """JSON with an explicit charset, so every client (also Windows PowerShell 5) reads Arabic correctly."""
    media_type = "application/json; charset=utf-8"


class RateLimiter:
    """At most `per_minute` /ask calls per client in any 60 seconds (in memory; the assistant is the only
    endpoint that does real work per call). 4 Dec 2026."""

    def __init__(self, per_minute: int):
        import collections
        import threading
        self.per_minute, self.hits, self.lock = per_minute, collections.defaultdict(collections.deque), threading.Lock()

    def allow(self, client: str) -> bool:
        import time
        now = time.monotonic()
        with self.lock:
            q = self.hits[client]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                return False
            q.append(now)
            if len(self.hits) > 10000:
                self.hits.clear()
            return True


def client_ip(request: Request) -> str:
    """Who asks, for the /ask limit. On Vercel (TRUST_PROXY=1) every call arrives through Vercel's proxy, so the
    visitor is the first address in X-Forwarded-For (Vercel sets it; a visitor cannot). Locally: the socket."""
    import os
    if os.getenv("TRUST_PROXY") == "1":
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.client.host if request.client else "?"


class DataSourceError(Exception):
    """Trino or the Gold tables could not be reached."""


def create_app(repo: GoldRepository | None = None, settings: Settings | None = None,
               laptops: GoldRepository | None = None) -> FastAPI:
    """`repo` reads the phones (Gold namespace gold), `laptops` the laptops (gold_laptops).
    Every data endpoint takes ?category=mobiles|laptops; without it the answer is about phones, as before."""
    settings = settings or Settings()
    if repo is None:
        repo = GoldRepository(cached(make_query(settings), settings.cache_seconds), settings.data_from)
    if laptops is None:
        laptops = GoldRepository(cached(make_query(settings, settings.laptops_schema), settings.cache_seconds),
                                 settings.data_from)
    repos = {"mobiles": repo, "laptops": laptops}
    limiter = RateLimiter(settings.ask_per_minute)

    app = FastAPI(title="CrossPrice API", version="1.0.0",
                  description="Phone and laptop prices from Amazon.eg and Noon, compared.",
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None,
                  default_response_class=UTF8JSON)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET"],
                       allow_headers=["*"])

    @app.exception_handler(DataSourceError)
    async def _source_down(_, exc):
        return JSONResponse(status_code=503, content={"detail": "Prices are temporarily unavailable."})

    def get_repo(category: str = Query("mobiles", pattern="(?i)^(mobiles|laptops)$",
                                         description="mobiles (default) or laptops (any letter case)")) -> GoldRepository:
        return repos[category.lower()]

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

    @r.get("/insights")
    def insights(rp: GoldRepository = Depends(get_repo)):
        """Market insights from the warehouse: store duel per day, price moves, generations, storage ladder,
        new vs refurbished, price bands, color premium, sellers per phone, stock."""
        return safe(rp.insights)

    @r.get("/insights/pipeline")
    def pipeline(rp: GoldRepository = Depends(get_repo)):
        """Data monitor: rows per day per store in Gold, Silver quarantine reasons, recent Silver runs."""
        return safe(rp.pipeline)

    @r.get("/ask")
    def ask(request: Request, q: str = Query(..., min_length=1, max_length=200, description="question in Arabic, English or Franco"),
            model: str | None = Query(None, max_length=80, description="phone or laptop from the previous answer (follow-ups)"),
            storage_gb: int | None = Query(None, ge=16, le=4096),
            condition: str | None = Query(None, pattern="^(new|used|refurbished)$"),
            category: str | None = Query(None, pattern="(?i)^(mobiles|laptops)$",
                                         description="category of the previous answer (follow-up questions)")):
        """Ask in your own words: the CrossPrice assistant (a model trained from scratch) answers from today's prices,
        about phones or laptops (it decides which; a laptop question is answered from gold_laptops)."""
        from api.assistant import nlu
        from api.assistant.answer import answer
        if not limiter.allow(client_ip(request)):
            raise HTTPException(status_code=429, detail="Too many questions; try again in a minute.")
        category = category.lower() if category else None
        try:
            parsed = nlu.parse(q, context_category=category)
        except FileNotFoundError:
            raise HTTPException(status_code=503, detail="The assistant is not trained yet.")
        ctx = None
        if category == "laptops" and model:
            ctx = {"model": model, "exact_model": True, "storage_gb": storage_gb, "condition": condition, "category": "laptops"}
        elif model in assistant_vocab.MODELS:
            ctx = {"model": model, "exact_model": True, "storage_gb": storage_gb, "condition": condition}
        return safe(answer, parsed, repos[parsed.get("category", "mobiles")], ctx)

    app.include_router(r)
    return app


app = create_app()
