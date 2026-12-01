"""Move the champion alias to a given version by hand, with the same trail.

uv run python -m pipelines.promote --version 7 --reason "restore after the rollback drill"
"""

import argparse
import sys

from pipelines.promotion import promote
from training.registry import MODEL_NAME, connect


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--reason", required=True, help="written to the promotion log")
    parser.add_argument("--model", default=MODEL_NAME)
    options = parser.parse_args(arguments)
    promote(connect(), options.version, options.model, options.reason)
    print(f"champion of {options.model} is now version {options.version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
