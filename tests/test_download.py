import gzip
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from data.download import ChecksumError, fetch

PAYLOAD = gzip.compress(b"id,loan_amnt\n1,1000\n")


@pytest.fixture
def source(tmp_path: Path) -> str:
    path = tmp_path / "source.csv.gz"
    path.write_bytes(PAYLOAD)
    return path.as_uri()


def test_first_download_writes_file_and_records_checksum(source: str, tmp_path: Path) -> None:
    target, lock = tmp_path / "raw" / "loans.csv.gz", tmp_path / "dataset.lock.json"

    fetch(source, target, lock)

    assert target.read_bytes() == PAYLOAD
    recorded = json.loads(lock.read_text(encoding="utf-8"))
    assert recorded["sha256"] == hashlib.sha256(PAYLOAD).hexdigest()
    assert recorded["bytes"] == len(PAYLOAD)


def test_changed_source_is_rejected_and_leaves_no_file(source: str, tmp_path: Path) -> None:
    target, lock = tmp_path / "loans.csv.gz", tmp_path / "dataset.lock.json"
    lock.write_text(json.dumps({"url": source, "bytes": 1, "sha256": "0" * 64}), encoding="utf-8")

    with pytest.raises(ChecksumError):
        fetch(source, target, lock)

    assert not target.exists()
    assert list(tmp_path.glob("*.part")) == []


def test_verified_file_is_not_downloaded_again(source: str, tmp_path: Path) -> None:
    target, lock = tmp_path / "loans.csv.gz", tmp_path / "dataset.lock.json"
    fetch(source, target, lock)

    fetch("file:///does/not/exist", target, lock)

    assert target.read_bytes() == PAYLOAD


class _Truncating(BaseHTTPRequestHandler):
    """Announces the full length and closes the connection halfway through."""

    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Length", str(len(PAYLOAD)))
        self.end_headers()
        self.wfile.write(PAYLOAD[: len(PAYLOAD) // 2])

    def log_message(self, format: str, *args: object) -> None:
        pass


def test_truncated_download_never_becomes_the_recorded_checksum(tmp_path: Path) -> None:
    server = HTTPServer(("127.0.0.1", 0), _Truncating)
    threading.Thread(target=server.handle_request, daemon=True).start()
    target, lock = tmp_path / "loans.csv.gz", tmp_path / "dataset.lock.json"

    try:
        with pytest.raises(ValueError, match="truncated"):
            fetch(f"http://127.0.0.1:{server.server_port}/loans.csv.gz", target, lock)
    finally:
        server.server_close()

    assert not target.exists()
    assert not lock.exists()


def test_non_gzip_response_is_rejected(tmp_path: Path) -> None:
    html = tmp_path / "login.html"
    html.write_bytes(b"<html>sign in</html>")
    target, lock = tmp_path / "loans.csv.gz", tmp_path / "dataset.lock.json"

    with pytest.raises(ValueError, match="gzip"):
        fetch(html.as_uri(), target, lock)

    assert not target.exists()
    assert not lock.exists()
