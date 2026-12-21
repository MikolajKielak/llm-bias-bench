"""The validate and render commands."""

from pathlib import Path

import pytest

from bias_bench.cli import main

REPO_TASKS = Path(__file__).parents[1] / "tasks"


def test_render_prints_one_prompt_per_condition(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["render", "framing", "--tasks-dir", str(REPO_TASKS), "--variant", "isomorph-factory"]) == 0
    captured = capsys.readouterr()
    assert captured.out.count("=== isomorph-factory |") == 2
    assert "| gain |" in captured.out and "| loss |" in captured.out
    assert "Reply with only the letter of your choice." in captured.out
    assert captured.err == ""  # every framing variant is complete, so nothing is skipped


def test_render_unknown_variant(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["render", "framing", "--tasks-dir", str(REPO_TASKS), "--variant", "no-such-variant"]) == 1
    assert "no runnable variant 'no-such-variant'" in capsys.readouterr().err


def test_validate_repository_tasks(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", "--tasks-dir", str(REPO_TASKS)]) == 0
    assert "ok: framing.yaml" in capsys.readouterr().out


def test_validate_reports_a_broken_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "broken.yaml").write_text("id: broken\n", encoding="utf-8")
    assert main(["validate", "--tasks-dir", str(tmp_path)]) == 1
    assert "broken.yaml is not a valid task file" in capsys.readouterr().err
