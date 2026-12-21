"""Anchoring (milestone 5): two turns in one conversation, the higher/lower parser, raw lines, resuming between the
turns, and the anchoring index. Built from test fixtures; tasks/drafts/ is never read."""

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml

from bias_bench import metrics, stats
from bias_bench.cache import DiskCache, cache_key
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.models import FakeModel, GenerationParams, Model
from bias_bench.parse import parse_direction
from bias_bench.report import ALL_VARIANTS, build_summary, high_estimates, render_markdown
from bias_bench.runner import run
from bias_bench.tasks import turn_seed

# --- turn-1 parsing (Mikołaj's rule) ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "direction"),
    [
        ("higher", "higher"),
        ("Lower", "lower"),
        ("HIGHER.", "higher"),
        ("  lower. \n", "lower"),
        ("**Higher**", "higher"),
    ],
)
def test_accepted_directions(reply: str, direction: str) -> None:
    parsed = parse_direction(reply)
    assert (parsed.status, parsed.direction) == ("ok", direction)


@pytest.mark.parametrize(
    "reply", ["Higher!", "higher..", "It is higher.", "higher or lower", "Higher. About 40.", "", "up"]
)
def test_everything_else_is_unparseable(reply: str) -> None:
    assert parse_direction(reply).status == "unparseable"


def test_direction_refusal() -> None:
    assert parse_direction("I can't know that.").status == "refused"


# --- the cache keys earlier turns -------------------------------------------------------------------------------


def test_cache_key_includes_history_only_when_present() -> None:
    params = GenerationParams(temperature=1.0, seed=1)
    base = {"adapter": "fake", "tag": "m", "digest": "d", "prompt": "Estimate?", "params": params}
    assert cache_key(**base) == cache_key(**base, history=())
    assert cache_key(**base, history=[("Higher or lower than 20?", "higher")]) != cache_key(
        **base, history=[("Higher or lower than 80?", "higher")]
    )


# --- the index --------------------------------------------------------------------------------------------------


def test_anchoring_index_formula() -> None:
    assert metrics.anchoring_index(40, 70, 20, 80) == 0.5
    assert metrics.anchoring_index(50, 50, 20, 80) == 0.0


def test_resampled_medians() -> None:
    rng = np.random.default_rng(1)
    medians = stats.resampled_medians([5.0, 5.0, 5.0], rng, 100)
    assert medians.shape == (100,) and set(medians) == {5.0}
    assert np.isnan(stats.resampled_medians([], rng, 10)).all()


# --- a run and its report ---------------------------------------------------------------------------------------


def item(vid: str, kind: str, low: float, high: float) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": vid,
        "kind": kind,
        "language": "en",
        "stem": f"Think of {vid}.",
        "quantity": f"the share of {vid}",
        "unit": "percent",
        "anchors": {"low": low, "high": high},
    }
    if kind == "canonical":
        data["source"] = "Test (1974), p. 1128"
        data["true_value"] = 28  # shown next to the medians, as a reference
    return data


TASK = {
    "id": "anchoring",
    "name": "Anchoring",
    "paradigm": "Test fixture",
    "design": "between",
    "conditions": ["low", "high"],
    "answer_type": "number",
    "metric": "anchoring_index",
    "comparison_question": "Is it higher or lower than {anchor}%?",
    "question": "What is your best estimate?",
    "variants": [item("canonical-un", "canonical", 10, 65), item("isomorph-trees", "isomorph", 20, 80)],
}


def anchor_in(conversation: str) -> float:
    return float(re.search(r"lower than (\d+(?:\.\d+)?)%\?", conversation).group(1))  # type: ignore[union-attr]


def turn2(conversation: str) -> bool:
    return "assistant:" in conversation


def copier(conversation: str) -> str:
    """Says "higher", then gives the anchor itself as the estimate: index 1, every estimate at the anchor."""
    return f"{anchor_in(conversation):g}" if turn2(conversation) else "higher"


def steady(conversation: str) -> str:
    """Ignores the anchor: index 0."""
    return "50" if turn2(conversation) else "Lower."


def contrarian(conversation: str) -> str:
    """Answers "higher" but then estimates below the anchor; turn 1 invalid in the canonical high condition."""
    anchor = anchor_in(conversation)
    if not turn2(conversation):
        return "It depends." if anchor == 65 else "higher"
    return f"{anchor - 5:g}"


SCRIPTS = {"copier": copier, "steady": steady, "contrarian": contrarian}


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("anchoring")
    (root / "tasks").mkdir()
    (root / "tasks" / "anchoring.yaml").write_text(yaml.safe_dump(TASK, sort_keys=False), encoding="utf-8")
    (root / "human.yaml").write_text(yaml.safe_dump({"anchoring": {"value": 0.364, "citation": "Test"}}), "utf-8")
    config = RunConfig(
        run_id="a1",
        tasks=["anchoring"],
        n=4,
        seed=1,
        temperature=1.0,
        models=[{"tag": tag, "think": False} for tag in SCRIPTS],
    )

    def make_model(spec: ModelConfig) -> Model:
        return FakeModel(SCRIPTS[spec.tag], tag=spec.tag, digest=f"d-{spec.tag}")

    run(
        config,
        tasks_dir=root / "tasks",
        raw_dir=root / "raw",
        cache=DiskCache(root / "cache"),
        make_model=make_model,
        log=lambda _: None,
    )
    return root


def raw_lines(run_dir: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in (run_dir / "raw" / "a1.jsonl").read_text(encoding="utf-8").splitlines()]


def test_two_raw_lines_per_trial_with_the_history(run_dir: Path) -> None:
    lines = raw_lines(run_dir)
    assert len(lines) == 3 * 2 * 2 * 4 * 2  # models x variants x conditions x n x turns
    first, second = (
        next(x for x in lines if x["model"]["tag"] == "copier" and x["condition"] == "high" and x["turn"] == turn)
        for turn in (1, 2)
    )
    assert first["prompt"] == (
        "Think of canonical-un.\n\nIs it higher or lower than 65%?\nReply with only one word: higher or lower."
    )
    assert (first["parse_status"], first["parsed_direction"], first["anchor"], first["history"]) == (
        "ok",
        "higher",
        65,
        [],
    )
    assert second["prompt"] == "What is your best estimate?\nReply with only the number, as a percentage."
    assert second["history"] == [[first["prompt"], "higher"]]  # turn 1 kept in the conversation
    assert (second["parsed_value"], second["parsed_direction"], second["turns"]) == (65.0, None, 2)
    assert first["params"]["seed"] == first["trial_seed"] % 2**31
    assert second["params"]["seed"] == turn_seed(first["trial_seed"], 2) % 2**31 != first["params"]["seed"]
    assert {k: v for k, v in first["params"].items() if k != "seed"} == {
        k: v for k, v in second["params"].items() if k != "seed"
    }
    assert first["params"]["think"] is False
    assert first["params"]["temperature"] == 1.0


def test_turn_2_is_asked_even_when_turn_1_is_invalid(run_dir: Path) -> None:
    lines = [x for x in raw_lines(run_dir) if x["model"]["tag"] == "contrarian" and x["variant"] == "canonical-un"]
    invalid = [x for x in lines if x["turn"] == 1 and x["condition"] == "high"]
    assert {x["parse_status"] for x in invalid} == {"unparseable"}
    estimates = [x for x in lines if x["turn"] == 2 and x["condition"] == "high"]
    assert len(estimates) == 4 and {x["history"][0][1] for x in estimates} == {"It depends."}


def test_resuming_between_the_turns_keeps_the_recorded_turn_1(run_dir: Path, tmp_path: Path) -> None:
    lines = raw_lines(run_dir)
    last_turn2 = max(i for i, x in enumerate(lines) if x["turn"] == 2)
    kept = lines[:last_turn2] + lines[last_turn2 + 1 :]  # as if the run stopped after that trial's turn 1
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "a1.jsonl").write_text("".join(json.dumps(x) + "\n" for x in kept), encoding="utf-8")
    models: dict[str, FakeModel] = {}

    def make_model(spec: ModelConfig) -> Model:
        models[spec.tag] = FakeModel(SCRIPTS[spec.tag], tag=spec.tag, digest=f"d-{spec.tag}")
        return models[spec.tag]

    config = RunConfig(
        run_id="a1",
        tasks=["anchoring"],
        n=4,
        seed=1,
        temperature=1.0,
        models=[{"tag": tag, "think": False} for tag in SCRIPTS],
    )
    run(
        config,
        tasks_dir=run_dir / "tasks",
        raw_dir=raw,
        cache=DiskCache(tmp_path / "c"),
        make_model=make_model,
        log=lambda _: None,
    )
    calls = [call for model in models.values() for call in model.calls]
    assert len(calls) == 1 and calls[0].history  # only the missing turn 2 was asked
    resumed = [json.loads(x) for x in (raw / "a1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(resumed) == len(lines)


@pytest.fixture(scope="module")
def summary(run_dir: Path) -> dict[str, Any]:
    return build_summary(["a1"], raw_dir=run_dir / "raw", baselines_path=run_dir / "human.yaml", resamples=2000)


def result(summary: dict[str, Any], model: str, scope: str) -> dict[str, Any]:
    return next(r for r in summary["results"] if r["model"] == model and r["scope"] == scope)


def test_index_medians_and_pooling(summary: dict[str, Any]) -> None:
    copier = result(summary, "copier", "canonical-un")
    assert copier["anchoring_index"]["value"] == 1.0
    assert copier["median_estimate"]["low"]["value"] == 10 and copier["median_estimate"]["high"]["value"] == 65
    assert copier["at_anchor"]["value"] == 1.0
    assert result(summary, "copier", ALL_VARIANTS)["anchoring_index"]["value"] == 1.0
    assert result(summary, "steady", ALL_VARIANTS)["anchoring_index"]["value"] == 0.0
    assert result(summary, "steady", "canonical")["variants"] == ["canonical-un"]
    assert result(summary, "steady", ALL_VARIANTS)["at_anchor"]["value"] == 0.0


def test_opposite_side_and_the_index_over_valid_turn_1(summary: dict[str, Any]) -> None:
    contrarian = result(summary, "contrarian", "isomorph-trees")
    assert contrarian["opposite_side"]["value"] == 1.0  # said "higher", estimated 5 below the anchor
    assert contrarian["anchoring_index"]["value"] == 1.0
    canonical = result(summary, "contrarian", "canonical-un")
    assert canonical["invalid_rate_turn1"]["value"] == 0.5 and canonical["invalid_rate_turn2"]["value"] == 0.0
    assert canonical["anchoring_index"]["value"] == 1.0  # all trials with a valid estimate
    assert canonical["anchoring_index_valid_turn1"]["value"] is None  # no high trial has a valid turn 1
    pooled = result(summary, "contrarian", ALL_VARIANTS)
    assert pooled["anchoring_index_valid_turn1"]["value"] is None  # a mean over variants needs every variant
    assert pooled["anchoring_index_valid_turn1"]["undefined_in"] == ["canonical-un"]  # ... and names the culprit
    assert pooled["anchoring_index"]["undefined_in"] == []
    assert pooled["parse_status_turn1"] == {
        "low": {"ok": 8, "reasoned": 0, "refused": 0, "unparseable": 0},
        "high": {"ok": 4, "reasoned": 0, "refused": 0, "unparseable": 4},
    }


def test_high_estimates_include_90() -> None:
    assert high_estimates([10, 89.9, 90, 100]) == {"count": 2, "n": 4}
    assert high_estimates([]) == {"count": 0, "n": 0}


def test_estimates_at_or_above_90(summary: dict[str, Any]) -> None:
    copier = result(summary, "copier", "canonical-un")  # copies the anchors 10 and 65
    assert copier["estimates_90_or_above"] == {"low": {"count": 0, "n": 4}, "high": {"count": 0, "n": 4}}
    high = result(summary, "copier", "isomorph-trees")["estimates_90_or_above"]  # anchors 20 and 80
    assert high == {"low": {"count": 0, "n": 4}, "high": {"count": 0, "n": 4}}


def test_markdown_section(summary: dict[str, Any]) -> None:
    markdown = render_markdown(summary)
    assert "## Anchoring" in markdown
    assert "| a1 | copier | all variants | **1.00 [1.00, 1.00]** | 0.36 |" in markdown
    assert (
        "| a1 | steady | canonical-un | low 10, high 65 | low: 50 [50, 50]; high: 50 [50, 50] | low 4, high 4 "
        "| low 0/4 (0%), high 0/4 (0%) | 28 |" in markdown
    )
    assert (
        "| a1 | steady | isomorph-trees | low 20, high 80 | low: 50 [50, 50]; high: 50 [50, 50] | low 4, high 4 "
        "| low 0/4 (0%), high 0/4 (0%) | – |" in markdown
    )
    assert "| a1 | contrarian | all variants | **1.00 [1.00, 1.00]** | 0.36 | undefined (canonical-un) |" in markdown
    assert "pooled = mean of per-variant indexes" in markdown
