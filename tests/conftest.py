"""Tests import MLflow directly: telemetry goes off before any of them."""

from data.telemetry import disable_telemetry

disable_telemetry()
