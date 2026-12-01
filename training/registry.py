"""Everything the pipeline needs from the MLflow server and its model registry.

Aliases replace the deprecated stages (ADR-0004). Models are stored with skops,
which loads only the types explicitly allowed, instead of unpickling anything.
"""

import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import mlflow
import numpy as np
import numpy.typing as npt
import pandas as pd
import skops.io
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from mlflow.models import infer_signature

from training.features import model_input
from training.model import probability

MODEL_NAME = "credit-risk"
EXPERIMENT = "credit-risk"
CHAMPION = "champion"
CHALLENGER = "challenger"
TRUSTED_PREFIXES = ("sklearn.", "lightgbm.", "numpy.", "scipy.", "collections.")


def connect() -> MlflowClient:
    # MLflow prints an emoji with each run link, which a cp1252 Windows console cannot encode.
    os.environ.setdefault("MLFLOW_SUPPRESS_PRINTING_URL_TO_STDOUT", "true")
    uri = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
    mlflow.set_tracking_uri(uri)
    return MlflowClient()


def trusted_types(model: Any) -> list[str]:
    """Types skops must be told to trust; anything outside the model libraries is refused."""
    found: list[str] = sorted(skops.io.get_untrusted_types(data=skops.io.dumps(model)))
    foreign = [name for name in found if not name.startswith(TRUSTED_PREFIXES)]
    if foreign:
        raise ValueError(f"model carries unexpected types: {foreign}")
    return found


def log_candidate(
    model: Any, sample: pd.DataFrame, columns: Sequence[str], name: str = MODEL_NAME
) -> str:
    """Log the calibrated pipeline in the active run and return its registry version."""
    inputs = model_input(sample, columns)
    info = mlflow.sklearn.log_model(
        sk_model=model,
        name="model",
        serialization_format="skops",
        skops_trusted_types=trusted_types(model),
        signature=infer_signature(inputs, model.predict_proba(inputs)),
        pyfunc_predict_fn="predict_proba",
        registered_model_name=name,
    )
    return str(info.registered_model_version)


def version_of(client: MlflowClient, alias: str, name: str = MODEL_NAME) -> str | None:
    try:
        return str(client.get_model_version_by_alias(name, alias).version)
    except MlflowException as error:
        if error.error_code in ("RESOURCE_DOES_NOT_EXIST", "INVALID_PARAMETER_VALUE"):
            return None
        raise


@dataclass(frozen=True)
class LoadedModel:
    version: str
    columns: list[str]
    tags: dict[str, str]
    model: Any

    def score(self, frame: pd.DataFrame) -> npt.NDArray[np.float64]:
        """Probability of default for rows that carry the served feature columns."""
        result = self.model.predict(model_input(frame, self.columns))
        return np.asarray(result, dtype="float64")[:, 1]


def load(client: MlflowClient, alias_or_version: str, name: str = MODEL_NAME) -> LoadedModel:
    """Load by alias (champion, challenger) or by version number."""
    if alias_or_version.isdigit():
        version = client.get_model_version(name, alias_or_version)
    else:
        version = client.get_model_version_by_alias(name, alias_or_version)
    model = mlflow.pyfunc.load_model(f"models:/{name}/{version.version}")
    schema = model.metadata.get_input_schema()
    return LoadedModel(
        version=str(version.version),
        columns=[str(name) for name in schema.input_names()],
        tags=dict(version.tags),
        model=model,
    )


def in_memory_score(
    model: Any, frame: pd.DataFrame, columns: Sequence[str]
) -> npt.NDArray[np.float64]:
    return probability(model, frame, columns)
