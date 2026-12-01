"""Return the champion alias to the version it replaced.

    uv run python -m pipelines.rollback

The API picks the change up within its refresh interval.
"""

import argparse
import sys

from pipelines.promotion import rollback
from training.registry import MODEL_NAME, connect


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=MODEL_NAME)
    options = parser.parse_args(arguments)
    version = rollback(connect(), options.model)
    print(f"champion of {options.model} is now version {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
