"""Self-check for _commit_merged_upstream subject fallback.

Run with the project venv: ``.venv/bin/python tests/test_operations.py``
(or pytest). Needs no network; repos are scratch dirs under /tmp/kilo.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from git_worktrees_mcp.operations import _commit_merged_upstream


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _rev(repo: Path, ref: str) -> str:
    return _git(repo, "rev-parse", ref).stdout.strip()


def _commit(repo: Path, msg: str, content: str, name: str = "f.txt") -> str:
    (repo / name).write_text(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", msg)
    return _rev(repo, "HEAD")


def _build_repo() -> Path:
    repo = Path(tempfile.mkdtemp(dir="/tmp/kilo", prefix="wt-subject-"))
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    _commit(repo, "base", "base")
    _git(repo, "branch", "up")
    return repo


def test_subject_match_merged() -> None:
    repo = _build_repo()
    _git(repo, "checkout", "-q", "up")
    _commit(repo, "Add feature X", "content-upstream")
    _git(repo, "checkout", "-q", "-b", "topic", "main")
    tip = _commit(repo, "Add feature X", "content-topic-different")
    ok, how, det = _commit_merged_upstream(repo, tip, "up")
    assert (ok, how) == (True, "subject"), (ok, how, det)
    assert det["subject_matches"].get("Add feature X") == _rev(repo, "up")


def test_exact_and_cherry_still_work() -> None:
    repo = _build_repo()
    ok, how, _ = _commit_merged_upstream(repo, "up", "up")
    assert (ok, how) == (True, "exact")

    _git(repo, "checkout", "-q", "-b", "topic", "main")
    (repo / "g.txt").write_text("same")
    _git(repo, "add", "g.txt")
    _git(repo, "commit", "-m", "Add feature Y")
    tip = _rev(repo, "topic")
    _git(repo, "checkout", "-q", "up")
    # unrelated commit first so the cherry-pick cannot fast-forward
    _commit(repo, "Unrelated upstream work", "upside", name="h.txt")
    _git(repo, "cherry-pick", tip)
    ok, how, _ = _commit_merged_upstream(repo, tip, "up")
    assert (ok, how) == (True, "cherry")


def test_unique_and_partial_subject_not_merged() -> None:
    repo = _build_repo()
    _git(repo, "checkout", "-q", "up")
    _commit(repo, "Add feature X", "content-upstream")

    _git(repo, "checkout", "-q", "-b", "topic", "main")
    tip = _commit(repo, "Unique feature Z", "zzz")
    ok, how, det = _commit_merged_upstream(repo, tip, "up")
    assert (ok, how) == (False, "not_merged"), (ok, how, det)
    assert det["subject_matches"] == {}

    _git(repo, "checkout", "-q", "-b", "topic2", "main")
    _commit(repo, "Add feature X", "different-x-again")
    _commit(repo, "Unique feature W", "w")
    ok, how, det = _commit_merged_upstream(repo, "topic2", "up")
    assert (ok, how) == (False, "not_merged"), (ok, how, det)
    assert list(det["subject_matches"]) == ["Add feature X"]


if __name__ == "__main__":
    for fn in (
        test_subject_match_merged,
        test_exact_and_cherry_still_work,
        test_unique_and_partial_subject_not_merged,
    ):
        fn()
        print(f"{fn.__name__}: OK")
    print("ALL OK")
