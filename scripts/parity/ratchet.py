# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
"""Parity ratchet: per-oracle floors in ratchet.json, so known gaps fail only when they grow.

An oracle without an entry must reach 0 breaking changes and passing tests. An entry
``{"breaking": N, "passed": M}`` allows at most N breaking changes and wants at least M
passing tests. Lower N and raise M as results improve; never loosen them to make a run pass.

The one exception is a deliberate change to what Ferrule generates: when a documented decision
renames or reshapes the public API, the floor rises with a ``reason`` that names the decision,
so the raise is auditable rather than silent. An entry that carries a ``reason`` is a floor a
human chose; an entry without one is a gap nobody has closed yet.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Mapping

RATCHET = Path(__file__).resolve().parent / "ratchet.json"
OK_STATUSES = frozenset({"passed", "skipped"})
REASONED = ["breaking", "passed", "reason"]


class RatchetError(ValueError):
    """ratchet.json is malformed."""


@dataclass(frozen=True, slots=True)
class Floor:
    """The worst result an oracle may have without failing."""

    breaking: int
    passed: int
    reason: str | None = None


def load(path: Path = RATCHET) -> dict[str, Floor]:
    """Read and validate the ratchet; a missing file is an empty ratchet."""
    if not path.is_file():
        return {}
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        msg = f"{path}: expected an object of oracle -> floor"
        raise RatchetError(msg)
    floors: dict[str, Floor] = {}
    for oracle, entry in cast("dict[str, object]", raw).items():
        values = cast("dict[str, object]", entry) if isinstance(entry, dict) else None
        if values is None or sorted(values) not in (["breaking", "passed"], REASONED):
            msg = f"{path}: {oracle} must be {{'breaking': N, 'passed': M}} or that plus 'reason'"
            raise RatchetError(msg)
        breaking, passed = values["breaking"], values["passed"]
        if not _count(breaking) or not _count(passed):
            msg = f"{path}: {oracle} floors must be non-negative integers"
            raise RatchetError(msg)
        reason = values.get("reason")
        if reason is not None and (not isinstance(reason, str) or not reason.strip()):
            msg = f"{path}: {oracle} reason must be a non-empty string"
            raise RatchetError(msg)
        floors[oracle] = Floor(cast("int", breaking), cast("int", passed), reason)
    return floors


def _count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _passed(tests: Mapping[str, object]) -> int:
    passed = tests.get("passed", 0)
    return passed if isinstance(passed, int) else 0


def judge(api: Mapping[str, object], tests: Mapping[str, object], floor: Floor | None) -> list[str]:
    """Return why a parity result fails its floor; empty when it passes."""
    breaking = api.get("breaking")
    if not isinstance(breaking, int):
        return ["verify failed"]
    status = str(tests.get("status", "skipped"))
    problems: list[str] = []
    if floor is None:
        if breaking:
            problems.append(f"breaking {breaking}, want 0")
        if status not in OK_STATUSES:
            problems.append(f"tests: {status}")
        return problems
    if breaking > floor.breaking:
        problems.append(f"breaking {breaking}, ratchet allows {floor.breaking}")
    passed = _passed(tests)
    if status != "skipped" and passed < floor.passed:
        problems.append(f"{passed} tests passed ({status}), ratchet wants at least {floor.passed}")
    return problems


def hints(api: Mapping[str, object], tests: Mapping[str, object], floor: Floor | None) -> list[str]:
    """Return how the floor can be tightened after a better result."""
    breaking = api.get("breaking")
    if floor is None or not isinstance(breaking, int):
        return []
    out: list[str] = []
    if breaking < floor.breaking:
        out.append(f"breaking {breaking} is below the ratchet's {floor.breaking}: lower it")
    passed = _passed(tests)
    if passed > floor.passed:
        out.append(f"{passed} tests passed, above the ratchet's {floor.passed}: raise it")
    return out
