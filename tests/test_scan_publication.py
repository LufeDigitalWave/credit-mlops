"""The scan run before anything is published (docs/publication.md, V1 to V5)."""

import subprocess
from pathlib import Path

import pytest

from scripts.scan_publication import Finding, load_baseline, scan, unaccepted

# Made up: a real id here would be one more thing the scan reports.
LOAN_ID = 987650321
USER = "someone"
EMAIL = "person@example.invalid"


def git(repo: Path, *arguments: str) -> None:
    identity = ["-c", "user.name=T", "-c", f"user.email={EMAIL}", "-c", "commit.gpgsign=false"]
    command = ["git", "-C", str(repo), *identity, *arguments]
    subprocess.run(command, check=True, capture_output=True)  # noqa: S603 - fixed arguments


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "rows.csv").write_text(f"id,amount\n{LOAN_ID},5000\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text(f"open C:\\Users\\{USER}\\project\n", encoding="utf-8")
    # Digits inside a decimal or a hash are not an id.
    (tmp_path / "clean.txt").write_text(f"0.{LOAN_ID} ab{LOAN_ID}cd\n", encoding="utf-8")
    git(tmp_path, "add", "rows.csv", "notes.md", "clean.txt")
    git(tmp_path, "commit", "-q", "-m", "add")
    # Deleting a file does not take it out of what a push publishes.
    git(tmp_path, "rm", "-q", "rows.csv", "notes.md")
    git(tmp_path, "commit", "-q", "-m", "remove")
    return tmp_path


def where(findings: list[Finding], kind: str) -> set[str]:
    return {finding.path for finding in findings if finding.kind == kind}


def test_a_planted_loan_id_is_found_in_a_deleted_file(repo: Path) -> None:
    findings = scan(repo, {LOAN_ID}, user=USER, emails=[])

    assert where(findings, "loan_id") == {"rows.csv"}


def test_a_profile_path_is_found_in_a_deleted_file(repo: Path) -> None:
    findings = scan(repo, set(), user=USER, emails=[])

    assert where(findings, "profile_path") == {"notes.md"}


def test_a_forbidden_email_is_found_in_the_commit_metadata(repo: Path) -> None:
    findings = scan(repo, set(), user=USER, emails=[EMAIL])

    assert where(findings, "email") == {"<commit metadata>"}


def test_nothing_forbidden_means_no_finding(repo: Path) -> None:
    assert scan(repo, {42424242}, user="nobody", emails=["other@example.invalid"]) == []


def test_a_reviewed_number_is_accepted_only_in_the_file_it_was_reviewed_in(repo: Path) -> None:
    findings = scan(repo, {LOAN_ID}, user=USER, emails=[])

    assert not where(unaccepted(findings, {("rows.csv", LOAN_ID)}), "loan_id")
    assert where(unaccepted(findings, {("other.csv", LOAN_ID)}), "loan_id") == {"rows.csv"}


def test_a_path_or_an_email_can_never_be_accepted(repo: Path) -> None:
    findings = scan(repo, set(), user=USER, emails=[EMAIL])
    everything = {(finding.path, finding.number) for finding in findings}

    assert unaccepted(findings, everything) == findings


def test_a_file_size_in_the_lockfile_is_not_an_id(repo: Path) -> None:
    lock = f'sdist = {{ url = "x", size = {LOAN_ID} }}\nid = {LOAN_ID + 1}\n'
    (repo / "uv.lock").write_text(lock, encoding="utf-8")
    git(repo, "add", "uv.lock")
    git(repo, "commit", "-q", "-m", "lock")

    findings = scan(repo, {LOAN_ID, LOAN_ID + 1}, user=USER, emails=[])

    assert {f.number for f in findings if f.path == "uv.lock"} == {LOAN_ID + 1}


def test_the_identity_on_an_annotated_tag_is_read(repo: Path) -> None:
    tagger = "tagger@example.invalid"
    git(repo, "-c", f"user.email={tagger}", "tag", "-a", "v1", "-m", "release")

    findings = scan(repo, set(), user=USER, emails=[tagger])

    assert where(findings, "email") == {"<tag object>"}


def test_the_baseline_file_accepts_what_it_lists_and_itself(tmp_path: Path) -> None:
    path = tmp_path / "baseline.toml"
    path.write_text(
        f'[[accepted]]\npath = "a.md"\nnumber = {LOAN_ID}\nreason = "example"\n', encoding="utf-8"
    )

    assert load_baseline(path, name="scripts/b.toml") == {
        ("a.md", LOAN_ID),
        ("scripts/b.toml", LOAN_ID),
    }
