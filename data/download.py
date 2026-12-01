"""Download the Lending Club accepted-loans file from Kaggle (anonymous endpoint).

The first download records size and SHA-256 in data/dataset.lock.json. Every later
run verifies the file against that record, so a silently changed source fails loudly.
"""

import hashlib
import json
import urllib.request
from pathlib import Path

URL = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "wordsforthewise/lending-club/accepted_2007_to_2018Q4.csv.gz"
)
ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "raw" / "accepted_2007_to_2018Q4.csv.gz"
LOCK = ROOT / "dataset.lock.json"
CHUNK = 1 << 20
GZIP_MAGIC = b"\x1f\x8b"


class ChecksumError(RuntimeError):
    """The file does not match the recorded checksum."""


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def fetch(url: str = URL, target: Path = TARGET, lock: Path = LOCK) -> None:
    expected = json.loads(lock.read_text(encoding="utf-8"))["sha256"] if lock.exists() else None
    if target.exists() and expected == sha256(target):
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    try:
        # URL is a constant https endpoint; tests pass file:// URIs.
        with urllib.request.urlopen(url, timeout=120) as response, partial.open("wb") as out:  # noqa: S310
            while chunk := response.read(CHUNK):
                out.write(chunk)
            announced = response.headers.get("Content-Length")
        # http.client ends a dropped connection silently when reading in chunks.
        size = partial.stat().st_size
        if announced is not None and size != int(announced):
            raise ValueError(f"truncated download: {size} of {announced} bytes")
        with partial.open("rb") as handle:
            if handle.read(2) != GZIP_MAGIC:
                raise ValueError("response is not a gzip file (sign-in page or changed endpoint?)")
        digest = sha256(partial)
        if expected and digest != expected:
            raise ChecksumError(f"sha256 {digest} differs from recorded {expected}")
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)

    if not expected:
        record = {"url": url, "bytes": size, "sha256": digest}
        lock.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    fetch()
    print(f"ok: {TARGET} ({TARGET.stat().st_size} bytes, sha256 {sha256(TARGET)})")
