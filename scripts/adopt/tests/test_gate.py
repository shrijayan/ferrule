# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
"""The adopt gate: a newer Ferrule that generates the same files is no drift."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

from scripts.adopt.gate import drift, lock_drift

if TYPE_CHECKING:
    from pathlib import Path

LOCK: dict[str, object] = {
    "files": {"a.py": "1"},
    "forge_commit": "aaa",
    "generator": "ferrule-gen 0.0.0",
    "lock_version": 2,
    "spec_sha256": "s",
}
NEWER = {**LOCK, "forge_commit": "bbb", "generator": "ferrule-gen 0.1.0"}


def test_lock_drift_leaves_out_which_ferrule_wrote_the_lock() -> None:
    assert lock_drift(LOCK, NEWER) == []


def test_lock_drift_names_the_fields_that_changed() -> None:
    changed = {**NEWER, "files": {"a.py": "2"}, "spec_sha256": "t"}
    assert lock_drift(LOCK, changed) == ["files", "spec_sha256"]


def run(repo: Path, *args: str) -> str:
    config = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
    argv = ["git", "-C", str(repo), *config, *args]
    return subprocess.run(argv, capture_output=True, text=True, check=True).stdout  # noqa: S603


def commit(repo: Path, files: dict[str, str]) -> str:
    for name, text in files.items():
        (repo / name).write_text(text)
    run(repo, "add", "-A")
    run(repo, "commit", "-qm", "x")
    return run(repo, "rev-parse", "HEAD").strip()


def test_drift_ignores_a_newer_generator_but_not_a_changed_file(tmp_path: Path) -> None:
    run(tmp_path, "init", "-q")
    pinned = commit(tmp_path, {"a.py": "x\n", "ferrule.lock": json.dumps(LOCK)})
    commit(tmp_path, {"ferrule.lock": json.dumps(NEWER)})
    assert drift(tmp_path, pinned) == ""
    commit(tmp_path, {"a.py": "y\n"})
    assert "a.py" in drift(tmp_path, pinned)
