"""In-process Prometheus-compatible metrics collector and system diagnostics."""

from __future__ import annotations

import threading
import time
from collections import defaultdict

from fastapi import APIRouter, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

_lock = threading.Lock()
_request_counts: dict[tuple[str, str, int], int] = defaultdict(int)
_request_latency_sum_ms: dict[str, float] = defaultdict(float)


class MetricsMiddleware(BaseHTTPMiddleware):
    """Record per-route request counts and cumulative latency in milliseconds."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        path = request.url.path
        with _lock:
            _request_counts[(request.method, path, response.status_code)] += 1
            _request_latency_sum_ms[path] += elapsed_ms
        return response


metrics_router = APIRouter(tags=["Observability"])


@metrics_router.get("/metrics")
def prometheus_metrics() -> Response:
    """Expose Prometheus text exposition format metrics."""
    lines = [
        "# HELP nexuserp_http_requests_total Total HTTP requests handled",
        "# TYPE nexuserp_http_requests_total counter",
    ]
    with _lock:
        for (method, path, code), count in sorted(_request_counts.items()):
            lines.append(
                f'nexuserp_http_requests_total{{method="{method}",path="{path}",status="{code}"}} {count}'
            )
        lines.append("# HELP nexuserp_http_latency_ms_sum Cumulative latency in ms")
        lines.append("# TYPE nexuserp_http_latency_ms_sum counter")
        for path, lat in sorted(_request_latency_sum_ms.items()):
            lines.append(f'nexuserp_http_latency_ms_sum{{path="{path}"}} {round(lat, 2)}')
    return Response(content="\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")
