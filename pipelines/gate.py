"""The promotion rule: same rows, same metrics, a margin beyond noise (ADR-0014)."""

import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from decision.profit import Labels, Scores
from training.metrics import bootstrap_auc_gain, summary

CONFIG = Path(__file__).resolve().parent / "gate.toml"


@dataclass(frozen=True)
class GateConfig:
    min_auc_gain: float
    max_ece_increase: float
    gate_months: int
    resamples: int

    @classmethod
    def from_toml(cls, path: Path = CONFIG) -> "GateConfig":
        return cls(**tomllib.loads(path.read_text(encoding="utf-8")))


def compare(
    labels: Labels, champion: Scores, candidate: Scores, config: GateConfig
) -> dict[str, Any]:
    metrics = {"champion": summary(labels, champion), "candidate": summary(labels, candidate)}
    gain = bootstrap_auc_gain(labels, candidate, champion, config.resamples)
    increase = metrics["candidate"]["ece"] - metrics["champion"]["ece"]
    checks = {
        "auc_gain": bool(gain.point >= config.min_auc_gain),
        "beyond_noise": bool(gain.low > 0),
        "calibration": bool(increase <= config.max_ece_increase),
    }
    return {
        "rows": len(labels),
        "metrics": metrics,
        "auc_gain": vars(gain),
        "ece_increase": float(increase),
        "rule": asdict(config),
        "checks": checks,
        "promote": all(checks.values()),
    }
