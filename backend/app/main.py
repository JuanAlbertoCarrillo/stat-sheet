from __future__ import annotations

import time
from collections import defaultdict
from threading import Lock

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.core.engine import QueryEngine
from app.schemas.api_models import HealthResponse, QueryRequest, QueryResponse
from app.schemas.pipeline import PipelineResult

CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

RATE_LIMIT_MAX_REQUESTS = 20
RATE_LIMIT_WINDOW_SECONDS = 60


class InMemoryRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def is_allowed(self, client_ip: str) -> bool:
        now = time.monotonic()
        window_start = now - self.window_seconds
        with self._lock:
            hits = [timestamp for timestamp in self._hits[client_ip] if timestamp > window_start]
            if len(hits) >= self.max_requests:
                self._hits[client_ip] = hits
                return False
            hits.append(now)
            self._hits[client_ip] = hits
            return True


_rate_limiter = InMemoryRateLimiter(RATE_LIMIT_MAX_REQUESTS, RATE_LIMIT_WINDOW_SECONDS)


def _client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client is not None:
        return request.client.host
    return "unknown"


def get_query_engine(settings: Settings = Depends(get_settings)) -> QueryEngine:
    return QueryEngine(settings=settings)


def pipeline_to_response(result: PipelineResult) -> QueryResponse:
    return QueryResponse(
        status=result.status,  # type: ignore[arg-type]
        columns=result.columns,
        rows=result.rows,
        sql=result.sql,
        summary=result.summary,
        error=result.error,
        warning=result.warning,
        latency_ms=result.latency_ms,
    )


def create_app() -> FastAPI:
    app = FastAPI(title="Stat-Sheet API", version="1.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, HTTPException):
            raise exc
        return JSONResponse(
            status_code=500,
            content={
                "status": "invalid_request",
                "error": "Internal server error",
            },
        )

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    @app.post("/api/v1/query", response_model=QueryResponse)
    def run_query(
        body: QueryRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
        engine: QueryEngine = Depends(get_query_engine),
    ) -> QueryResponse | JSONResponse:
        if not _rate_limiter.is_allowed(_client_ip(request)):
            return JSONResponse(
                status_code=429,
                content={
                    "status": "invalid_request",
                    "error": "Rate limit exceeded. Try again later.",
                },
            )

        started = time.perf_counter()
        query = body.query

        if not query or not query.strip():
            return _invalid_request_response("Query cannot be empty", started)

        if len(query) > settings.max_query_length:
            return _invalid_request_response(
                f"Query exceeds maximum length of {settings.max_query_length} characters",
                started,
            )

        result = engine.run(query)
        return pipeline_to_response(result)

    return app


def _invalid_request_response(message: str, started: float) -> QueryResponse:
    latency_ms = int((time.perf_counter() - started) * 1000)
    return QueryResponse(
        status="invalid_request",
        error=message,
        latency_ms=latency_ms,
    )


app = create_app()
