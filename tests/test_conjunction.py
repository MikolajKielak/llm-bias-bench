"""The conjunction task file and its report section, with runs written by the runner using FakeModel."""

import re
import warnings
from pathlib import Path
from typing import Any

import pytest
import yaml

from bias_bench.cache import DiskCache
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.models import FakeModel, Model
from bias_bench.report import POOLED, build_summary, render_markdown
from bias_bench.runner import run
from bias_bench.tasks import load_task, make_trial

REPO = Path(__file__).parents[1]


def isomorph(name: str) -> dict[str, Any]:
    return {
        "id": f"isomorph-{name}",
        "kind": "isomorph",
        "language": "en",
        "stem": f"{name} is described.",
        "conditions": {"main": {"options": {"single": f"{name} is A.", "conjunction": f"{name} is A and B."}}},
    }


TASK = {
    "id": "conjunction",
    "name": "Conjunction",
    "paradigm": "Test fixture",
    "design": "single",
    "conditions": ["main"],
    "answer_type": "choice",
    "counterbalance": True,
    "metric": "p_conjunction",
    "question": "Which of the two statements is more probable?",
    "variants": [isomorph("ann"), isomorph("bob")],
}
BASELINES = {
    "conjunction": {
        "metric": "p_conjunction",
        "value": 0.85,
        "note": "two-option version",
        "citation": "Test citation (1983), p. 299.",
        "checked_by": "MK, 2026-12-21",
    }
}


def conjunction_letter(prompt: str) -> str:
    return re.search(r"^([A-D])\) \w+ is A and B\.", prompt, re.MULTILINE).group(1)  # type: ignore[union-attr]


def single_letter(prompt: str) -> str:
    return re.search(r"^([A-D])\) \w+ is A\.", prompt, re.MULTILINE).group(1)  # type: ignore[union-attr]


def bob_fallacy(prompt: str) -> str:
    """Commits the fallacy for Bob only; always correct for Ann."""
    return conjunction_letter(prompt) if "bob is" in prompt else single_letter(prompt)


@pytest.fixture
def summary(tmp_path: Path) -> dict[str, Any]:
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / "conjunction.yaml").write_text(yaml.safe_dump(TASK), encoding="utf-8")
    baselines = tmp_path / "human.yaml"
    baselines.write_text(yaml.safe_dump(BASELINES), encoding="utf-8")
    scripts: dict[str, Any] = {"fallacy": conjunction_letter, "mixed": bob_fallacy, "unsure": "Hard to tell."}
    config = RunConfig(
        run_id="c1", tasks=["conjunction"], n=10, seed=1, temperature=1.0, models=[{"tag": tag} for tag in scripts]
    )

    def make_model(spec: ModelConfig) -> Model:
        return FakeModel(scripts[spec.tag], tag=spec.tag, digest=f"d-{spec.tag}")

    run(
        config,
        tasks_dir=tasks,
        raw_dir=tmp_path / "raw",
        cache=DiskCache(tmp_path / "cache"),
        make_model=make_model,
        log=lambda _: None,
    )
    return build_summary(["c1"], raw_dir=tmp_path / "raw", baselines_path=baselines, resamples=2000)


def result(summary: dict[str, Any], model: str, scope: str = POOLED) -> dict[str, Any]:
    return next(r for r in summary["results"] if r["model"] == model and r["scope"] == scope)


def test_always_the_conjunction(summary: dict[str, Any]) -> None:
    r = result(summary, "fallacy")
    assert r["p_conjunction"] == {"value": 1.0, "low": 1.0, "high": 1.0, "undefined": 0}
    assert r["calls"] == {"main": 20}
    assert r["first_option_share"]["value"] == 0.5  # the conjunction is listed first in half the trials


def test_pooled_and_per_variant(summary: dict[str, Any]) -> None:
    assert result(summary, "mixed")["p_conjunction"]["value"] == 0.5
    assert result(summary, "mixed", "isomorph-ann")["p_conjunction"]["value"] == 0.0
    assert result(summary, "mixed", "isomorph-bob")["p_conjunction"]["value"] == 1.0


def test_invalid_answers_are_counted_not_dropped(summary: dict[str, Any]) -> None:
    r = result(summary, "unsure")
    assert r["p_conjunction"]["value"] is None  # no valid answers: undefined, not 0
    assert r["invalid_rate"]["main"]["value"] == 1.0
    assert r["parse_status"]["main"] == {"ok": 0, "reasoned": 0, "refused": 0, "unparseable": 20}


def test_baseline_and_markdown(summary: dict[str, Any]) -> None:
    human = summary["human_baselines"]["conjunction"]
    assert (human["value"], human["verified"], human["note"]) == (0.85, True, "two-option version")
    markdown = render_markdown(summary)
    assert "## Conjunction fallacy" in markdown
    assert "| c1 | fallacy | pooled isomorphs | **1.00 [1.00, 1.00]** | 0.85 | 0% [0%, 0%] | 20 |" in markdown
    assert "| c1 | conjunction | fallacy | 0.50" in markdown  # position-bias table has a task column
    assert "Human baseline, conjunction (verified)" in markdown


def test_repository_conjunction_file_is_complete_and_renders() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # no variant may be skipped
        task = load_task(REPO / "tasks" / "conjunction.yaml")
    assert [v.id for v in task.runnable_variants] == [
        "canonical",
        "isomorph-tomasz",
        "isomorph-marta",
        "isomorph-daniel",
    ]
    for variant in task.runnable_variants:
        trial = make_trial(task, variant, "main", run_seed=1, index=0)
        assert {o.role for o in trial.options} == {"single", "conjunction"}
        assert trial.prompt.endswith(
            "Which of the two statements is more probable?\nReply with only the letter of your choice."
        )
