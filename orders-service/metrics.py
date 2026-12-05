"""LAB 16 - Metricas de Prometheus para orders-service."""
import time

from fastapi import Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

# Counter: solo sube. Total de solicitudes HTTP.
REQUESTS = Counter(
    "orders_requests_total", "Total de solicitudes HTTP",
    ["method", "endpoint", "status"],
)
# Histogram: distribucion de tiempos de respuesta.
LATENCY = Histogram(
    "orders_request_duration_seconds", "Duracion de las solicitudes HTTP",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)
# Counter de negocio: ordenes (reservas) creadas.
ORDERS_CREATED = Counter("orders_created_total", "Total de ordenes creadas")
# Gauge: sube y baja. Ordenes activas ahora mismo.
ORDERS_ACTIVE = Gauge("orders_active", "Ordenes activas")
# Counter: consultas al catalogo de espacios.
CATALOG_CALLS = Counter("catalog_api_calls_total", "Llamadas al catalogo de espacios")


async def metrics_middleware(request: Request, call_next):
    """Mide cada solicitud. Usa la ruta de la plantilla (/orders/{id}) para no
    crear una serie nueva por cada id."""
    if request.url.path == "/metrics":
        return await call_next(request)
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        endpoint = getattr(route, "path", request.url.path)
        LATENCY.labels(request.method, endpoint).observe(time.perf_counter() - start)
        REQUESTS.labels(request.method, endpoint, str(status)).inc()


def metrics_endpoint() -> Response:
    """Cuerpo del endpoint GET /metrics (formato de texto de Prometheus)."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
