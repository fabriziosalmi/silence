"""FastAPI server implementation.

REST API for Silence query execution and management.
"""

import logging
import time

try:
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from pydantic import BaseModel

    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    FastAPI = None
    BaseModel = object

from silence.resilience import CircuitBreaker, RateLimiter, RateLimitExceeded

logger = logging.getLogger(__name__)


class QueryRequest(BaseModel):
    """Query request model."""

    query: str
    context: dict | None = None
    max_level: str | None = None  # L0/L1/L2
    timeout_ms: float | None = None


class QueryResponse(BaseModel):
    """Query response model."""

    query_id: str
    query: str
    response: str
    level_used: str
    latency_ms: float
    confidence: float
    cached: bool


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str
    uptime_seconds: float


def create_app(
    enable_rate_limiting: bool = True,
    enable_circuit_breaker: bool = True,
    enable_cors: bool = True,
) -> FastAPI:
    """Create FastAPI application.

    Args:
        enable_rate_limiting: Enable rate limiting middleware
        enable_circuit_breaker: Enable circuit breaker
        enable_cors: Enable CORS middleware

    Returns:
        FastAPI application instance
    """
    if not FASTAPI_AVAILABLE:
        raise ImportError("FastAPI not installed. Run: pip install fastapi uvicorn")

    app = FastAPI(
        title="Silence API",
        description="Multi-level AI inference system with semantic zoom",
        version="0.3.0",
    )

    # Middleware
    if enable_cors:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # Resilience components
    rate_limiter = RateLimiter() if enable_rate_limiting else None
    circuit_breaker = CircuitBreaker() if enable_circuit_breaker else None

    # Application state
    start_time = time.time()
    query_count = 0

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        """Rate limiting middleware."""
        if rate_limiter and request.url.path.startswith("/api/"):
            try:
                rate_limiter.acquire(key=request.client.host)
            except RateLimitExceeded as e:
                return JSONResponse(
                    status_code=429,
                    content={"error": "Rate limit exceeded", "message": str(e)},
                )

        response = await call_next(request)
        return response

    @app.get("/health", response_model=HealthResponse)
    async def health_check():
        """Health check endpoint."""
        return HealthResponse(
            status="healthy",
            version="0.3.0",
            uptime_seconds=time.time() - start_time,
        )

    @app.get("/metrics")
    async def metrics():
        """Prometheus metrics endpoint."""
        # This would integrate with MetricsCollector
        return {"message": "Metrics endpoint - integrate with PrometheusExporter"}

    @app.post("/api/query", response_model=QueryResponse)
    async def execute_query(request: QueryRequest):
        """Execute a query through Silence routing.

        Args:
            request: Query request

        Returns:
            Query response with result
        """
        nonlocal query_count
        query_count += 1

        query_id = f"q_{int(time.time())}_{query_count}"
        start = time.time()

        try:
            # Circuit breaker protection
            if circuit_breaker:
                result = circuit_breaker.call(_execute_query_internal, request)
            else:
                result = _execute_query_internal(request)

            latency_ms = (time.time() - start) * 1000

            return QueryResponse(
                query_id=query_id,
                query=request.query,
                response=result["response"],
                level_used=result["level"],
                latency_ms=latency_ms,
                confidence=result["confidence"],
                cached=result.get("cached", False),
            )

        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise HTTPException(status_code=500, detail=str(e)) from e

    @app.get("/api/stats")
    async def get_stats():
        """Get system statistics."""
        stats = {
            "uptime_seconds": time.time() - start_time,
            "total_queries": query_count,
        }

        if rate_limiter:
            stats["rate_limiter"] = rate_limiter.get_stats()

        if circuit_breaker:
            stats["circuit_breaker"] = circuit_breaker.get_stats()

        return stats

    @app.post("/api/silence")
    async def check_silence(query: str, confidence: float):
        """Check silence decision for a query.

        Args:
            query: Query string
            confidence: Confidence score

        Returns:
            Silence decision
        """
        # This would integrate with SilenceEngine
        return {
            "query": query,
            "silence_type": "PROBABLE",
            "should_respond": True,
            "message": "Integrate with SilenceEngine",
        }

    return app


def _execute_query_internal(request: QueryRequest) -> dict:
    """Internal query execution (mock for now).

    Args:
        request: Query request

    Returns:
        Query result dict
    """
    # TODO: Integrate with actual Router
    return {
        "response": f"Mock response for: {request.query}",
        "level": "L1",
        "confidence": 0.85,
        "cached": False,
    }


if __name__ == "__main__":
    import uvicorn

    app = create_app()
    # Binds all interfaces intentionally for containerized deployment
    uvicorn.run(app, host="0.0.0.0", port=8000)  # nosec B104
