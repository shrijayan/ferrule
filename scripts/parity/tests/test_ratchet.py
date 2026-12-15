# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
"""The parity ratchet: an oracle with known gaps fails only when it gets worse."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from scripts.parity.ratchet import Floor, RatchetError, hints, judge, load

if TYPE_CHECKING:
    from pathlib import Path


def api(breaking: int | None) -> dict[str, object]:
    return {"breaking": breaking, "additive": 0}


def outcome(status: str = "passed", passed: int = 10) -> dict[str, object]:
    return {"status": status, "passed": passed, "failed": 0, "errors": 0}


def test_without_a_floor_needs_zero_breaking_and_passing_tests() -> None:
    assert judge(api(0), outcome(), None) == []
    assert judge(api(0), {"status": "skipped"}, None) == []
    assert judge(api(1), outcome(), None) == ["breaking 1, want 0"]
    assert judge(api(0), outcome("pytest exit 1"), None) == ["tests: pytest exit 1"]
    assert judge(api(None), outcome(), None) == ["verify failed"]


def test_a_floor_allows_known_gaps() -> None:
    floor = Floor(breaking=5, passed=8)
    assert judge(api(5), outcome("pytest exit 1", 8), floor) == []
    assert judge(api(3), outcome("passed", 9), floor) == []
    assert judge(api(0), {"status": "skipped"}, floor) == []


def test_a_floor_catches_regressions() -> None:
    floor = Floor(breaking=5, passed=8)
    assert judge(api(6), outcome(passed=8), floor) == ["breaking 6, ratchet allows 5"]
    assert judge(api(5), outcome("timeout", 0), floor) == [
        "0 tests passed (timeout), ratchet wants at least 8"
    ]
    assert judge(api(None), outcome(), floor) == ["verify failed"]


def test_hints_say_when_to_tighten() -> None:
    floor = Floor(breaking=5, passed=8)
    assert hints(api(5), outcome(passed=8), floor) == []
    assert hints(api(3), outcome(passed=9), floor) == [
        "breaking 3 is below the ratchet's 5: lower it",
        "9 tests passed, above the ratchet's 8: raise it",
    ]
    assert hints(api(0), outcome(), None) == []


def test_load(tmp_path: Path) -> None:
    path = tmp_path / "ratchet.json"
    path.write_text(json.dumps({"ogx": {"breaking": 343, "passed": 444}}), encoding="utf-8")
    assert load(path) == {"ogx": Floor(breaking=343, passed=444)}
    assert load(tmp_path / "missing.json") == {}


def test_a_floor_may_carry_the_reason_it_rose(tmp_path: Path) -> None:
    path = tmp_path / "ratchet.json"
    path.write_text(
        json.dumps({"papr": {"breaking": 99, "passed": 0, "reason": "ADR 0023 renames"}}),
        encoding="utf-8",
    )
    assert load(path) == {"papr": Floor(breaking=99, passed=0, reason="ADR 0023 renames")}


@pytest.mark.parametrize(
    "raw",
    [
        [],
        {"ogx": []},
        {"ogx": {"breaking": 1}},
        {"ogx": {"breaking": -1, "passed": 0}},
        {"ogx": {"breaking": 1, "passed": "many"}},
        {"ogx": {"breaking": 1, "passed": 1, "extra": 1}},
        {"ogx": {"breaking": 1, "passed": 1, "reason": ""}},
        {"ogx": {"breaking": 1, "passed": 1, "reason": 3}},
    ],
)
def test_load_rejects_bad_floors(tmp_path: Path, raw: object) -> None:
    path = tmp_path / "ratchet.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(RatchetError):
        load(path)


def test_real_ratchet_is_valid() -> None:
    load()
