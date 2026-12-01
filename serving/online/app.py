"""Online scoring API. Local use only: no authentication, published on 127.0.0.1."""

import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, suppress
from typing import Annotated, Any, Literal, Protocol

import pandas as pd
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from prometheus_client import values as prometheus_values
from pydantic import BaseModel, ConfigDict, Field

from serving.core import ModelProvider, ModelUnavailable

logger = logging.getLogger("serving")
MAX_BODY_BYTES = 1024
ROUTES = ("/v1/score", "/ready", "/health", "/metrics")
QUIET_ROUTES = ("/health", "/metrics")
# This machine, and the name Prometheus uses inside the Compose network. Any other
# Host header is a web page reaching the port through its own DNS name.
ALLOWED_HOSTS = ("localhost", "127.0.0.1", "api")


class FeatureReader(Protocol):
    def loaded_month(self) -> str | None: ...

    def fetch(self, loan_ids: list[int], columns: list[str]) -> pd.DataFrame: ...


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    loan_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)]


class ScoreResponse(BaseModel):
    loan_id: int
    probability_of_default: float
    decision: Literal["approve", "reject"]
    cutoff: float
    model_version: str
    feature_month: str


class Metrics:
    def __init__(self) -> None:
        # Importing Feast sets PROMETHEUS_MULTIPROC_DIR, which turns counters into
        # files shared by name. This API is a single process: keep them in memory.
        prometheus_values.ValueClass = prometheus_values.MutexValue
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "credit_requests_total", "HTTP requests", ["route", "status"], registry=self.registry
        )
        self.latency = Histogram(
            "credit_request_seconds",
            "Request duration",
            ["route"],
            buckets=(0.005, 0.01, 0.02, 0.035, 0.05, 0.075, 0.1, 0.2, 0.5, 1, 2.5),
            registry=self.registry,
        )
        self.scores = Histogram(
            "credit_score_probability",
            "Predicted probability of default",
            buckets=(0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.75, 1.0),
            registry=self.registry,
        )
        self.decisions = Counter(
            "credit_decisions_total", "Decisions", ["decision"], registry=self.registry
        )
        self.model_version = Gauge(
            "credit_model_version", "Model version in service", registry=self.registry
        )


def create_app(
    provider: ModelProvider,
    features: FeatureReader,
    lifespan: Callable[[FastAPI], AbstractAsyncContextManager[None]] | None = None,
) -> FastAPI:
    # The built-in documentation pages load their scripts from a CDN.
    app = FastAPI(
        title="credit-risk scoring", version="1", lifespan=lifespan, docs_url=None, redoc_url=None
    )
    # Added first, so the observer below wraps it and refusals are counted too.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(ALLOWED_HOSTS))
    metrics = Metrics()

    @app.middleware("http")
    async def observe(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        started = time.perf_counter()
        request_id = uuid.uuid4().hex
        # A fixed set of labels: arbitrary paths must not create new time series.
        route = request.url.path if request.url.path in ROUTES else "unmatched"
        length = request.headers.get("content-length")
        response: Response
        if request.method == "POST" and length is None:
            response = JSONResponse({"detail": "content-length required"}, status_code=411)
        elif length is not None and (not length.isdigit() or int(length) > MAX_BODY_BYTES):
            response = JSONResponse({"detail": "request body too large"}, status_code=413)
        else:
            try:
                response = await call_next(request)
            except Exception as error:
                logger.error(
                    json.dumps({"event": "unhandled_error", "error": type(error).__name__})
                )
                response = JSONResponse({"detail": "internal error"}, status_code=500)
        elapsed = time.perf_counter() - started
        metrics.requests.labels(route, str(response.status_code)).inc()
        metrics.latency.labels(route).observe(elapsed)
        if route not in QUIET_ROUTES:
            # Never the loan id, a feature value or a score.
            logger.info(
                json.dumps(
                    {
                        "event": "request",
                        "request_id": request_id,
                        "route": route,
                        "status": response.status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                    }
                )
            )
        response.headers["x-request-id"] = request_id
        return response

    def serving_state() -> tuple[Any, str]:
        try:
            decider = provider.current()
        except ModelUnavailable:
            raise HTTPException(503, "model unavailable") from None
        try:
            month = features.loaded_month()
        except Exception as error:
            logger.error(json.dumps({"event": "store_error", "error": type(error).__name__}))
            raise HTTPException(503, "feature store unavailable") from None
        if month is None:
            raise HTTPException(503, "features not loaded")
        return decider, month

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, Any]:
        decider, month = serving_state()
        return {
            "model_version": decider.model.version,
            "feature_month": month,
            "cutoff": decider.cutoff,
        }

    @app.post("/v1/score")
    def score(request: ScoreRequest) -> ScoreResponse:
        decider, month = serving_state()
        try:
            frame = features.fetch([request.loan_id], decider.model.columns)
        except Exception as error:
            logger.error(json.dumps({"event": "store_error", "error": type(error).__name__}))
            raise HTTPException(503, "feature store unavailable") from None
        if frame.empty:
            # The store may have been emptied by a reload after the month was read.
            if serving_state()[1] != month:
                raise HTTPException(503, "features are being reloaded")
            raise HTTPException(404, "loan not in the loaded month")
        if frame["feature_month"].iloc[0] != month:
            raise HTTPException(409, "features of this loan do not match the loaded month")
        result = decider.decide(frame).iloc[0]
        probability = float(result["probability_of_default"])
        decision: Literal["approve", "reject"] = "approve" if result["approved"] else "reject"
        metrics.scores.observe(probability)
        metrics.decisions.labels(decision).inc()
        metrics.model_version.set(float(decider.model.version))
        return ScoreResponse(
            loan_id=request.loan_id,
            probability_of_default=probability,
            decision=decision,
            cutoff=decider.cutoff,
            model_version=decider.model.version,
            feature_month=month,
        )

    @app.get("/metrics")
    def prometheus() -> Response:
        with suppress(ModelUnavailable):
            metrics.model_version.set(float(provider.current().model.version))
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    return app
