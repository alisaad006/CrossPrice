"""API settings, read from environment variables (docker-compose sets them)."""
import os
from dataclasses import dataclass, field


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    trino_host: str = field(default_factory=lambda: os.getenv("TRINO_HOST", "localhost"))
    trino_port: int = field(default_factory=lambda: int(os.getenv("TRINO_PORT", "8085")))
    trino_user: str = field(default_factory=lambda: os.getenv("TRINO_USER", "crossprice-api"))
    trino_catalog: str = field(default_factory=lambda: os.getenv("TRINO_CATALOG", "iceberg"))
    trino_schema: str = field(default_factory=lambda: os.getenv("TRINO_SCHEMA", "gold"))
    # laptops live in their own Gold namespace (spark_jobs/gold_writer.gold_namespace)
    laptops_schema: str = field(default_factory=lambda: os.getenv("TRINO_LAPTOPS_SCHEMA", "gold_laptops"))
    ask_per_minute: int = field(default_factory=lambda: int(os.getenv("ASK_PER_MINUTE", "30")))
    cache_seconds: int = field(default_factory=lambda: int(os.getenv("API_CACHE_SECONDS", "60")))
    # Days before this are the pipeline's test runs (8 Oct to 16 Nov 2026: 10 Amazon and 50 Noon listings a day, one
    # bad match on 24 Oct). They stay in Bronze/Silver/Gold; the API just does not show them. Empty = show every day.
    data_from: str = field(default_factory=lambda: os.getenv("DATA_FROM", "2026-11-17").strip())
    cors_origins: list[str] = field(default_factory=lambda: _list(
        os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")))
    # Where the Gold tables are read from (11 Dec 2026): "trino" = the lakehouse on this PC (default, Docker),
    # "postgres" = the copy in Supabase that scripts/publish_supabase.py writes after every Gold run (the live site).
    data_backend: str = field(default_factory=lambda: os.getenv("DATA_BACKEND", "trino").strip().lower())
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "").strip())
