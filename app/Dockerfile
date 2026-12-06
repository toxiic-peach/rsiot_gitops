# ---- Стадия 1: зависимости + тесты ----
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m unittest discover -s tests -v

# ---- Стадия 2: финальный образ ----
FROM python:3.12-slim
ARG APP_VERSION=1.0.0
LABEL org.bstu.course="RSIOT" \
      org.bstu.student.id="230244" \
      org.bstu.variant="31" \
      org.bstu.student.slug="230244-v31" \
      org.bstu.github="toxiic-peach"
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8111 \
    APP_VERSION=${APP_VERSION}
RUN groupadd --system --gid 10001 app && useradd --system --uid 10001 --gid app app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app:app . .
USER 10001:10001
EXPOSE 8111
STOPSIGNAL SIGTERM
CMD ["python", "main.py"]
