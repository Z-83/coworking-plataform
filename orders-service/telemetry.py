"""LAB 15 - Trazas distribuidas con OpenTelemetry.

Configura el envio de trazas (OTLP/gRPC) hacia Jaeger (o un OTel Collector)
e instrumenta FastAPI, SQLAlchemy y HTTPX.
"""
import os

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# En Docker Compose: http://jaeger:4317  |  En local: http://localhost:4317
OTEL_ENDPOINT = os.getenv("OTEL_ENDPOINT", "http://localhost:4317")
SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "orders-service")


def setup_telemetry(app, engine=None):
    """Llamar una sola vez al arrancar la aplicacion."""
    resource = Resource.create({"service.name": SERVICE_NAME})
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=OTEL_ENDPOINT, insecure=True)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    # Cada solicitud HTTP a FastAPI genera una traza.
    # /metrics y /health se excluyen para no llenar Jaeger de ruido.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="metrics,health")
    # Cada consulta SQL genera un span hijo.
    if engine is not None:
        SQLAlchemyInstrumentor().instrument(engine=engine)
    # Cada llamada HTTP saliente (httpx) genera un span hijo.
    HTTPXClientInstrumentor().instrument()
    return trace.get_tracer(SERVICE_NAME)
