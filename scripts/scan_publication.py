"""Looks for what must not be published, in every blob of every commit.

    uv run python -m scripts.scan_publication

A loan id match is a lead to be read, not a proof: counts collide with ids. Matches
already read are listed, with their reason, in `scan_baseline.toml`; a path or an
e-mail is never accepted. Binary blobs are searched for the path and the e-mail
only; images are read by eye.
"""

import argparse
import os
import re
import subprocess
import tomllib
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

METADATA = "<commit metadata>"
TAG = "<tag object>"
BASELINE = "scripts/scan_baseline.toml"
# Download sizes in the lockfile are whole numbers in the range of the ids.
LOCK_SIZE = re.compile(r"\bsize = \d+")
APPLICATIONS = Path("data/processed/applications.parquet")
# A whole number: not part of a word or a hash, not the decimals of a float.
NUMBER = re.compile(r"(?<![0-9A-Za-z.])\d{5,}(?![0-9A-Za-z])")
# Addresses that are public by construction.
PUBLIC_EMAILS = ("@users.noreply.github.com", "noreply@anthropic.com")


@dataclass(frozen=True)
class Finding:
    kind: str
    path: str
    blob: str
    line: int
    text: str
    number: int = 0


def _git(repo: Path, *arguments: str, stdin: bytes | None = None) -> bytes:
    command = ["git", "-C", str(repo), *arguments]
    return subprocess.run(command, input=stdin, check=True, capture_output=True).stdout


def _blobs(repo: Path) -> Iterator[tuple[str, str, bytes]]:
    paths: dict[str, str] = {}
    for line in _git(repo, "rev-list", "--all", "--objects").decode("utf-8").splitlines():
        sha, _, path = line.partition(" ")
        paths[sha] = path
    output = _git(repo, "cat-file", "--batch", stdin="\n".join(paths).encode() + b"\n")
    position = 0
    while position < len(output):
        end = output.index(b"\n", position)
        sha, kind, size = output[position:end].decode().split()
        data = output[end + 1 : end + 1 + int(size)]
        position = end + 2 + int(size)
        if kind == "blob":
            yield sha, paths[sha], data
        elif kind == "tag":
            yield sha, TAG, data
    yield "", METADATA, _git(repo, "log", "--all", "--format=%an <%ae>%n%cn <%ce>%n%B")


def scan(repo: Path, loan_ids: set[int], user: str, emails: Iterable[str]) -> list[Finding]:
    profile = re.compile(rf"Users[\\/\-]+{re.escape(user)}(?![0-9A-Za-z])", re.IGNORECASE)
    forbidden = [email.lower() for email in emails]
    findings = []
    for sha, path, data in _blobs(repo):
        binary = b"\0" in data
        for number, text in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            kinds = []
            if profile.search(text):
                kinds.append("profile_path")
            if any(email in text.lower() for email in forbidden):
                kinds.append("email")
            findings += [Finding(kind, path, sha, number, text) for kind in kinds]
            if not binary:
                searched = LOCK_SIZE.sub("", text) if path == "uv.lock" else text
                findings += [
                    Finding("loan_id", path, sha, number, text, int(match))
                    for match in NUMBER.findall(searched)
                    if int(match) in loan_ids
                ]
    return findings


def load_baseline(path: Path, name: str = BASELINE) -> set[tuple[str, int]]:
    """Reviewed (file, number) pairs. The list itself necessarily holds the numbers."""
    entries = tomllib.loads(path.read_text(encoding="utf-8"))["accepted"]
    listed = {(entry["path"], int(entry["number"])) for entry in entries}
    return listed | {(name, number) for _, number in listed}


def unaccepted(findings: list[Finding], baseline: set[tuple[str, int]]) -> list[Finding]:
    return [
        finding
        for finding in findings
        if finding.kind != "loan_id" or (finding.path, finding.number) not in baseline
    ]


def private_emails(repo: Path) -> list[str]:
    """Author and committer addresses of a history, minus the public ones."""
    found = set(_git(repo, "log", "--all", "--format=%ae%n%ce").decode("utf-8").split())
    return sorted(email for email in found if not email.endswith(PUBLIC_EMAILS))


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."), help="history to scan")
    parser.add_argument(
        "--emails-from",
        type=Path,
        help="history whose private addresses must not appear; default: the scanned one",
    )
    parser.add_argument("--user", default=os.environ.get("USERNAME") or os.environ.get("USER"))
    parser.add_argument("--applications", type=Path, default=APPLICATIONS)
    parser.add_argument("--baseline", type=Path, default=Path(BASELINE))
    parser.add_argument("--show", type=int, default=3, help="lines printed per file")
    options = parser.parse_args(arguments)
    if not options.user:
        parser.error("no user name: pass --user")

    loan_ids = set(pd.read_parquet(options.applications, columns=["id"])["id"].tolist())
    emails = private_emails(options.emails_from or options.repo)
    everything = scan(options.repo, loan_ids, options.user, emails)
    findings = unaccepted(everything, load_baseline(options.baseline))

    grouped: dict[tuple[str, str], list[Finding]] = defaultdict(list)
    for finding in findings:
        grouped[finding.kind, finding.path].append(finding)
    print(f"loan ids loaded: {len(loan_ids)}; private addresses searched: {len(emails)}")
    for (kind, path), found in sorted(grouped.items()):
        versions = len({finding.blob for finding in found})
        print(f"{kind}  {path}: {len(found)} matches in {versions} versions")
        if kind == "loan_id":
            for text in sorted({finding.text.strip() for finding in found})[: options.show]:
                print(f"    {text[:120]}")
    print(f"accepted by the baseline: {len(everything) - len(findings)}")
    print(f"total findings: {len(findings)}")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
