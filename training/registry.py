"""Everything the pipeline needs from the MLflow server and its model registry.

Aliases replace the deprecated stages (ADR-0004). Whoever can write to the server
is not trusted to run code here: a model is read from one skops file with a fixed
name and a fixed list of types. The artifact never says how it is to be loaded.
"""

import os
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mlflow
import numpy as np
import numpy.typing as npt
import pandas as pd
import skops.io
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException
from mlflow.models import Model, infer_signature

from training.features import model_input
from training.model import probability

MODEL_NAME = "credit-risk"
EXPERIMENT = "credit-risk"
CHAMPION = "champion"
CHALLENGER = "challenger"
MODEL_FILE = "model.skops"
# What the two candidates carry beyond the skops defaults. A new kind of model
# means adding its types here, in a reviewed change.
TRUSTED_TYPES = frozenset(
    {
        "collections.OrderedDict",
        "lightgbm.basic.Booster",
        "lightgbm.sklearn.LGBMClassifier",
        "numpy.dtype",
        "sklearn.calibration._CalibratedClassifier",
        "sklearn.calibration._SigmoidCalibration",
    }
)


def connect() -> MlflowClient:
    # MLflow prints an emoji with each run link, which a cp1252 Windows console cannot encode.
    os.environ.setdefault("MLFLOW_SUPPRESS_PRINTING_URL_TO_STDOUT", "true")
    uri = os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
    mlflow.set_tracking_uri(uri)
    return MlflowClient()


def _allowed(found: list[str]) -> list[str]:
    foreign = sorted(set(found) - TRUSTED_TYPES)
    if foreign:
        raise ValueError(f"model carries unexpected types: {foreign}")
    return sorted(found)


def trusted_types(model: Any) -> list[str]:
    """Types skops must be told to trust; anything outside the list is refused."""
    return _allowed(skops.io.get_untrusted_types(data=skops.io.dumps(model)))


def read_model(directory: Path) -> Any:
    """Build the model of a downloaded artifact without running anything it brings."""
    path = directory / MODEL_FILE
    if not path.is_file():
        raise ValueError(f"model artifact has no {MODEL_FILE}")
    return skops.io.load(path, trusted=_allowed(skops.io.get_untrusted_types(file=path)))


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
        return np.asarray(probability(self.model, frame, self.columns), dtype="float64")


def load(client: MlflowClient, alias_or_version: str, name: str = MODEL_NAME) -> LoadedModel:
    """Load by alias (champion, challenger) or by version number."""
    if alias_or_version.isdigit():
        version = client.get_model_version(name, alias_or_version)
    else:
        version = client.get_model_version_by_alias(name, alias_or_version)
    with tempfile.TemporaryDirectory() as folder:
        # Not pyfunc.load_model: that obeys the artifact on format, trusted types and code.
        local = Path(
            mlflow.artifacts.download_artifacts(
                artifact_uri=f"models:/{name}/{version.version}", dst_path=folder
            )
        )
        model = read_model(local)
        schema = Model.load(str(local)).get_input_schema()  # type: ignore[no-untyped-call]
    return LoadedModel(
        version=str(version.version),
        columns=[str(name) for name in schema.input_names()],
        tags=dict(version.tags),
        model=model,
    )
