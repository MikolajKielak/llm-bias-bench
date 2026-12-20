"""Smoke tests: the package is installed and the CLI starts."""

import pytest

from bias_bench import __version__
from bias_bench.cli import main


def test_info_prints_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["info"]) == 0
    assert __version__ in capsys.readouterr().out


def test_missing_command_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as error:
        main([])
    assert error.value.code == 2
