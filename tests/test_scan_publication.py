"""The scan run before anything is published (docs/publication.md, V1 to V5)."""

import re
import subprocess
from pathlib import Path

import pytest

from scripts.scan_publication import Finding, load_baseline, main, scan, unaccepted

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

    here = {("rows.csv", LOAN_ID): re.compile("5000")}
    elsewhere = {("other.csv", LOAN_ID): re.compile("5000")}

    assert not where(unaccepted(findings, here), "loan_id")
    assert where(unaccepted(findings, elsewhere), "loan_id") == {"rows.csv"}


def test_a_reviewed_number_is_not_accepted_on_a_line_nobody_read(repo: Path) -> None:
    findings = scan(repo, {LOAN_ID}, user=USER, emails=[])
    reviewed = {("rows.csv", LOAN_ID): re.compile("loan_id")}

    assert where(unaccepted(findings, reviewed), "loan_id") == {"rows.csv"}


def test_a_path_or_an_email_can_never_be_accepted(repo: Path) -> None:
    findings = scan(repo, set(), user=USER, emails=[EMAIL])
    everything = {(finding.path, finding.number): re.compile("") for finding in findings}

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


def test_the_baseline_file_accepts_what_it_lists_and_its_own_entries(tmp_path: Path) -> None:
    path = tmp_path / "baseline.toml"
    path.write_text(
        f'[[accepted]]\npath = "a.md"\nnumber = {LOAN_ID}\nline = "id"\nreason = "example"\n',
        encoding="utf-8",
    )

    baseline = load_baseline(path, name="scripts/b.toml")

    assert set(baseline) == {("a.md", LOAN_ID), ("scripts/b.toml", LOAN_ID)}
    assert baseline["scripts/b.toml", LOAN_ID].search(f"number = {LOAN_ID}")
    assert not baseline["scripts/b.toml", LOAN_ID].search(f"{LOAN_ID},5000")


def commit(repo: Path, name: str, data: bytes, *identity: str) -> None:
    (repo / name).write_bytes(data)
    git(repo, "add", name)
    git(repo, *identity, "commit", "-q", "-m", name)


@pytest.mark.parametrize("path", [f"/home/{USER}/project", f"file:///C:/Users%5C{USER}%5Cproject"])
def test_a_profile_path_is_found_in_its_other_spellings(repo: Path, path: str) -> None:
    commit(repo, "log.txt", path.encode())

    assert "log.txt" in where(scan(repo, set(), user=USER, emails=[]), "profile_path")


def test_a_binary_that_is_not_an_image_cannot_pass_unread(repo: Path) -> None:
    commit(repo, "rows.log", f"{LOAN_ID}".encode("utf-16"))
    commit(repo, "chart.png", b"\x89PNG\r\n\x1a\n\0\0")

    assert where(scan(repo, set(), user=USER, emails=[]), "binary") == {"rows.log"}


def run(repo: Path, folder: Path, *extra: str) -> int:
    raw = folder / "raw.csv"
    # Longer terms are dropped from the prepared data but are rows of the dataset all the same.
    raw.write_text(f"id,term\n{LOAN_ID},60 months\nTotal amount: 3,\n", encoding="utf-8")
    baseline = folder / "baseline.toml"
    baseline.write_text("accepted = []\n", encoding="utf-8")
    common = ["--repo", str(repo), "--user", "nobody", "--raw", str(raw)]
    return main([*common, "--baseline", str(baseline), *extra])


def history(folder: Path, email: str) -> Path:
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    commit(folder, "a.txt", b"nothing\n", "-c", f"user.email={email}")
    return folder


PUBLIC = "1+x@users.noreply.github.com"


def test_every_loan_of_the_raw_file_is_searched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = history(tmp_path / "repo", EMAIL)
    commit(repo, "rows.csv", f"{LOAN_ID}\n".encode())

    assert run(repo, tmp_path) == 1
    assert "loan_id  rows.csv" in capsys.readouterr().out


def test_a_private_identity_new_to_the_copy_fails_the_scan(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    original = history(tmp_path / "original", EMAIL)
    copy = history(tmp_path / "copy", "new@example.invalid")

    assert run(copy, tmp_path, "--emails-from", str(original)) == 1
    assert "email  <commit metadata>" in capsys.readouterr().out


def test_a_clean_copy_passes_when_the_old_addresses_are_given(tmp_path: Path) -> None:
    original = history(tmp_path / "original", EMAIL)
    copy = history(tmp_path / "copy", PUBLIC)

    assert run(copy, tmp_path, "--emails-from", str(original)) == 0


@pytest.mark.parametrize("pointing_at_itself", [False, True])
def test_the_scan_refuses_to_run_with_no_address_to_search(
    tmp_path: Path, pointing_at_itself: bool
) -> None:
    copy = history(tmp_path / "copy", PUBLIC)
    extra = ["--emails-from", str(copy)] if pointing_at_itself else []

    with pytest.raises(SystemExit) as stopped:
        run(copy, tmp_path, *extra)

    assert stopped.value.code == 2


def test_the_tagger_address_counts_as_an_identity(tmp_path: Path) -> None:
    original = history(tmp_path / "original", EMAIL)
    copy = history(tmp_path / "copy", PUBLIC)
    git(copy, "-c", "user.email=tagger@example.invalid", "tag", "-a", "v1", "-m", "release")

    assert run(copy, tmp_path, "--emails-from", str(original)) == 1
