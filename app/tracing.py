"""Инициализация OpenTelemetry. Импортируется ДО кода приложения."""
from __future__ import annotations

import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter


def init_tracing() -> None:
    if os.getenv("OTEL_CONSOLE", "1") != "1":
        return
    service_name = os.getenv("OTEL_SERVICE_NAME", "telemetry")
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)


init_tracing()
