# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
"""Corpus floors: per-spec stages in floors.json that must keep passing.

A spec without an entry must pass every stage. An entry lists the stages the spec passes
today, so the nightly run fails only when one of them stops passing, and prints a hint when
another one starts to. Add stages as results improve; never remove one to make a run pass.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, cast

from scripts.corpus.harness import STAGES

if TYPE_CHECKING:
    from collections.abc import Mapping

FLOORS = Path(__file__).resolve().parent / "floors.json"


class FloorsError(ValueError):
    """floors.json is malformed."""


def load(path: Path = FLOORS) -> dict[str, frozenset[str]]:
    """Read and validate the floors; a missing file means every spec must pass every stage."""
    if not path.is_file():
        return {}
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        msg = f"{path}: expected an object of spec -> list of stages"
        raise FloorsError(msg)
    floors: dict[str, frozenset[str]] = {}
    for spec, entry in cast("dict[str, object]", raw).items():
        stages = cast("list[object]", entry) if isinstance(entry, list) else None
        if stages is None or not all(isinstance(s, str) and s in STAGES for s in stages):
            msg = f"{path}: {spec} must be a list of stages from {', '.join(STAGES)}"
            raise FloorsError(msg)
        if len(set(stages)) != len(stages):
            msg = f"{path}: {spec} lists a stage twice"
            raise FloorsError(msg)
        floors[spec] = frozenset(cast("list[str]", stages))
    return floors


def passed(report: Mapping[str, object]) -> set[str]:
    """Return the stages a corpus report records as passed."""
    raw = report.get("stages")
    stages = cast("dict[str, object]", raw) if isinstance(raw, dict) else {}
    return {
        name
        for name, result in stages.items()
        if isinstance(result, dict) and cast("dict[str, object]", result).get("ok") is True
    }


def judge(report: Mapping[str, object], floor: frozenset[str] | None) -> list[str]:
    """Return the stages that fell below the floor; empty when the report holds it."""
    ok = passed(report)
    want = floor if floor is not None else frozenset(STAGES)
    missing = [stage for stage in STAGES if stage in want and stage not in ok]
    return [f"{stage} failed, floor wants it" for stage in missing]


def hints(report: Mapping[str, object], floor: frozenset[str] | None) -> list[str]:
    """Return the stages that pass now but are not in the floor yet."""
    if floor is None:
        return []
    ok = passed(report)
    return [f"{stage} passes now: add it" for stage in STAGES if stage in ok and stage not in floor]
