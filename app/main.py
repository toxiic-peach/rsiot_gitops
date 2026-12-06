"""Точка входа: tracing инициализируется ДО приложения."""
import tracing  # noqa: F401  — SDK должен стартовать до кода приложения
from telemetry import main

if __name__ == "__main__":
    main()
