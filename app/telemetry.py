"""РўРµР»РµРјРµС‚СЂРёСЏ В«РЎРјР°СЂС‚Р”РѕРјР°В»: HTTP-СЃРµСЂРІРёСЃ СЃ РјРµС‚СЂРёРєР°РјРё Prometheus Рё OTel-С‚СЂРµР№СЃР°РјРё.

РџСЂРµС„РёРєСЃ РјРµС‚СЂРёРє Рё SLO Р±РµСЂСѓС‚СЃСЏ РёР· ENV (РІ Р»Р°Р±Рµ 8 вЂ” РёР· Helm values).
"""
from __future__ import annotations

import json
import os
import random
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from opentelemetry import trace
from prometheus_client import Counter, Gauge, Histogram, generate_latest

METRIC_PREFIX = os.getenv("METRIC_PREFIX", "web31_")
STU_ID = os.getenv("STU_ID", "unknown")
STU_VARIANT = os.getenv("STU_VARIANT", "unknown")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
ALERT_THRESHOLD_C = float(os.getenv("ALERT_THRESHOLD_C", "30"))
FAIL_RATE = float(os.getenv("FAIL_RATE", "0"))  # РёРјРёС‚Р°С†РёСЏ 5xx РґР»СЏ РїСЂРѕРІРµСЂРєРё Р°Р»РµСЂС‚РѕРІ
POD = socket.gethostname()

REQUESTS = Counter(
    f"{METRIC_PREFIX}http_requests_total",
    "Total HTTP requests",
    ["method", "status"],
)
DURATION = Histogram(
    f"{METRIC_PREFIX}http_request_duration_seconds",
    "HTTP request latency",
    ["method"],
)
ACTIVE = Gauge(
    f"{METRIC_PREFIX}active_connections",
    "In-flight HTTP requests",
)

tracer = trace.get_tracer("telemetry")


def evaluate_reading(temp: float, threshold: float = ALERT_THRESHOLD_C) -> dict:
    """Р‘РёР·РЅРµСЃ-Р»РѕРіРёРєР°: С‚СЂРµРІРѕРіР°, РµСЃР»Рё С‚РµРјРїРµСЂР°С‚СѓСЂР° РІС‹С€Рµ РїРѕСЂРѕРіР°."""
    return {"temp_c": temp, "threshold_c": threshold, "alert": temp > threshold}


class Handler(BaseHTTPRequestHandler):
    server_version = "Telemetry/" + APP_VERSION

    def _send(self, code: int, body: dict) -> None:
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        status = 200
        method = self.command
        ACTIVE.inc()
        started = time.perf_counter()
        url = urlparse(self.path)
        try:
            with tracer.start_as_current_span("http.request") as span:
                span.set_attribute("http.method", method)
                span.set_attribute("http.target", url.path)
                status = self._route(url, span)
        except Exception:  # noqa: BLE001
            status = 500
            self._send(500, {"error": "internal error"})
        finally:
            elapsed = time.perf_counter() - started
            DURATION.labels(method=method).observe(elapsed)
            REQUESTS.labels(method=method, status=str(status)).inc()
            ACTIVE.dec()

    def _route(self, url, span) -> int:
        if url.path == "/health/live":
            self._send(200, {"status": "alive"})
            return 200
        if url.path == "/health/ready":
            self._send(200, {"status": "ready", "pod": POD})
            return 200
        if url.path == "/metrics":
            data = generate_latest()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return 200
        if url.path == "/api/reading":
            q = parse_qs(url.query)
            device = q.get("device_id", ["unknown"])[0]
            try:
                temp = float(q.get("temp", ["0"])[0])
            except ValueError:
                self._send(400, {"error": "temp must be a number"})
                return 400
            # РёРјРёС‚Р°С†РёСЏ РѕС‚РєР°Р·Р°: РЅСѓР¶РЅРѕ РґР»СЏ РґРµРјРѕРЅСЃС‚СЂР°С†РёРё Р°Р»РµСЂС‚Р° 5xx > 3%
            if FAIL_RATE > 0 and random.random() < FAIL_RATE:
                with tracer.start_as_current_span("process.reading") as child:
                    child.set_attribute("device.id", device)
                    child.set_attribute("error", True)
                    child.set_status(trace.Status(trace.StatusCode.ERROR, "simulated 5xx"))
                self._send(500, {"error": "simulated failure", "device_id": device})
                return 500
            with tracer.start_as_current_span("process.reading") as child:
                result = evaluate_reading(temp)
                child.set_attribute("device.id", device)
                child.set_attribute("alert", result["alert"])
                child.set_attribute("temp.c", temp)
            self._send(200, {"device_id": device, **result, "pod": POD, "version": APP_VERSION})
            return 200
        if url.path == "/":
            self._send(200, {
                "service": "telemetry", "version": APP_VERSION, "release": "1.1.0", "pod": POD,
                "student_id": STU_ID, "variant": STU_VARIANT,
                "metric_prefix": METRIC_PREFIX, "fail_rate": FAIL_RATE,
            })
            return 200
        self._send(404, {"error": "not found"})
        return 404

    def log_message(self, fmt, *args) -> None:
        if not self.path.startswith("/health/"):
            print(f"{self.address_string()} {fmt % args}", flush=True)


def make_server(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("0.0.0.0", port), Handler)


def main() -> None:
    port = int(os.getenv("PORT", "8111"))
    print(
        f"telemetry start version={APP_VERSION} pod={POD} port={port} "
        f"STU_ID={STU_ID} STU_VARIANT={STU_VARIANT} "
        f"METRIC_PREFIX={METRIC_PREFIX} FAIL_RATE={FAIL_RATE}",
        flush=True,
    )
    make_server(port).serve_forever()


if __name__ == "__main__":
    main()

