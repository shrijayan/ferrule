# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
"""Corpus floors: a spec with known gaps fails only when a stage it passed stops passing."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from corpus.fetch import MANIFEST, parse_manifest
from scripts.corpus.floors import FloorsError, hints, judge, load
from scripts.corpus.harness import STAGES

if TYPE_CHECKING:
    from pathlib import Path


def report(*ok: str, failed: tuple[str, ...] = ()) -> dict[str, object]:
    stages: dict[str, object] = {s: {"ok": True} for s in ok}
    stages |= {s: {"ok": False, "error": "x"} for s in failed}
    return {"spec": "acme", "stages": stages}


def test_without_a_floor_every_stage_must_pass() -> None:
    assert judge(report(*STAGES), None) == []
    assert judge(report("fetch"), None)[0] == "convert failed, floor wants it"
    assert len(judge(report("fetch"), None)) == len(STAGES) - 1


def test_a_floor_fails_only_the_stages_it_lists() -> None:
    floor = frozenset({"fetch", "convert", "wheel"})
    assert judge(report("fetch", "convert", "wheel", failed=("ruff",)), floor) == []
    assert judge(report("fetch", "wheel", failed=("convert",)), floor) == [
        "convert failed, floor wants it"
    ]
    assert judge(report("fetch", "convert"), floor) == ["wheel failed, floor wants it"]


def test_hints_name_stages_that_started_passing() -> None:
    floor = frozenset({"fetch"})
    assert hints(report("fetch", "convert", failed=("generate",)), floor) == [
        "convert passes now: add it"
    ]
    assert hints(report("fetch", "convert"), None) == []


def test_load_reads_and_validates(tmp_path: Path) -> None:
    path = tmp_path / "floors.json"
    assert load(path) == {}
    path.write_text(json.dumps({"acme": ["fetch", "convert"]}))
    assert load(path) == {"acme": frozenset({"fetch", "convert"})}


@pytest.mark.parametrize(
    "raw",
    [
        [],
        {"acme": "fetch"},
        {"acme": ["fetch", "compile"]},
        {"acme": ["fetch", "fetch"]},
        {"acme": [1]},
    ],
)
def test_load_rejects_bad_floors(tmp_path: Path, raw: object) -> None:
    path = tmp_path / "floors.json"
    path.write_text(json.dumps(raw))
    with pytest.raises(FloorsError):
        load(path)


def test_checked_in_floors_name_tier1_specs() -> None:
    names = {s.name for s in parse_manifest(MANIFEST.read_text(encoding="utf-8")).tier1}
    assert set(load()) <= names
