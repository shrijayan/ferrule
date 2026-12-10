# Copyright 2026 Ferrule contributors
# SPDX-License-Identifier: Apache-2.0
import subprocess
import sys
from importlib.metadata import requires, version

import pytest

from ferrule import __version__
from ferrule.cli import UNIMPLEMENTED, main


@pytest.mark.parametrize("command", sorted(UNIMPLEMENTED))
def test_unimplemented(command: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([command]) == 2
    assert "FER0001 not implemented in this version" in capsys.readouterr().err


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_version_comes_from_the_ferrule_cli_distribution() -> None:
    assert __version__ == version("ferrule-cli")


def test_runtime_is_pinned_to_the_cli_version() -> None:
    assert f"ferrule-runtime=={__version__}" in (requires("ferrule-cli") or [])


def test_no_command() -> None:
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_module_entry() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "ferrule", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert proc.stdout.startswith("ferrule ")
