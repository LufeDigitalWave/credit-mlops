"""The single scoring path shared by the API and the batch job."""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd
from mlflow import MlflowClient

from decision.profit import Economics, approve, recorded_decision
from training.registry import LoadedModel, load

logger = logging.getLogger("serving")


class ModelUnavailable(RuntimeError):
    """No model has been loaded yet."""


@dataclass(frozen=True)
class Decider:
    """A model version together with the cutoff recorded on it."""

    model: LoadedModel
    cutoff: float
    economics: Economics

    def decide(self, frame: pd.DataFrame) -> pd.DataFrame:
        probabilities = self.model.score(frame)
        return pd.DataFrame(
            {
                "loan_id": frame["loan_id"].to_numpy(),
                "probability_of_default": probabilities,
                "approved": approve(probabilities, self.cutoff),
                "cutoff": self.cutoff,
                "model_version": self.model.version,
            }
        )


def load_decider(client: MlflowClient, version: str) -> Decider:
    model = load(client, version)
    cutoff, economics = recorded_decision(model.tags)
    return Decider(model, cutoff, economics)


class ModelProvider:
    """Keeps the champion in memory and swaps it when the alias moves.

    Requests never wait for the registry: refreshing happens apart from them, and
    an outage or a broken new version leaves the previous model in service.
    """

    def __init__(
        self, champion_version: Callable[[], str | None], load_version: Callable[[str], Decider]
    ) -> None:
        self._champion = champion_version
        self._load = load_version
        self._decider: Decider | None = None
        self.last_error: str | None = None

    def refresh(self) -> None:
        try:
            version = self._champion()
            if version is None:
                raise ModelUnavailable("no champion registered")
            if self._decider is None or version != self._decider.model.version:
                self._decider = self._load(version)
                logger.info('{"event": "model_loaded", "model_version": "%s"}', version)
            self.last_error = None
        except Exception as error:  # any failure keeps the current model
            self.last_error = type(error).__name__
            logger.warning('{"event": "model_refresh_failed", "error": "%s"}', self.last_error)

    def current(self) -> Decider:
        if self._decider is None:
            raise ModelUnavailable(self.last_error or "model not loaded yet")
        return self._decider

    def refresh_forever(self, interval_seconds: float, stop: threading.Event) -> None:
        while not stop.is_set():
            self.refresh()
            stop.wait(interval_seconds)
