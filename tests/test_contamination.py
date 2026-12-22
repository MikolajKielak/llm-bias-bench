"""Contamination gaps and the recognition probe, on small hand-made records and FakeModel runs."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import yaml

from bias_bench.cache import DiskCache
from bias_bench.cli import main
from bias_bench.config import RunConfig
from bias_bench.contamination import MEASURES, _share_gaps, comparisons
from bias_bench.figures import plot_gaps
from bias_bench.models import FakeModel
from bias_bench.probe import ProbeFile, build_probe, classify, load_probe, names_for, probe_trials, run_probe
from bias_bench.runner import RunError
from bias_bench.tasks import load_task, load_tasks

ROOT = Path(__file__).parents[1]
CORRECT = MEASURES["crt"][0]


def crt(variant: str, kind: str, item: str, correct: int, wrong: int, invalid: int = 0) -> list[dict[str, Any]]:
    base = {"variant": variant, "variant_kind": kind, "item": item, "condition": "main"}
    base |= {"answer_key": {"correct": 5, "intuitive": 10}}
    ok = [base | {"parse_status": "ok", "parsed_value": v} for v in [5] * correct + [10] * wrong]
    return ok + [base | {"parse_status": "unparseable", "parsed_value": None}] * invalid


def gaps(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {g["scope"]: g for g in _share_gaps(records, CORRECT, resamples=500, seed=1)}


def test_gap_is_canonical_minus_isomorphs_with_its_own_interval() -> None:
    g = gaps(crt("c", "canonical", "x", 18, 2) + crt("i", "isomorph", "x", 4, 16))["all"]
    assert (g["canonical"]["value"], g["isomorphs"]["value"], g["gap"]["value"]) == (0.9, 0.2, 0.7)
    assert 0.4 < g["gap"]["low"] < 0.7 < g["gap"]["high"] < 1 and g["gap_excludes_zero"]
    assert g["canonical_outside_isomorph_range"] is None  # one isomorph is not a range


def test_canonical_inside_or_outside_the_isomorph_range() -> None:
    canonical, low = crt("c", "canonical", "x", 5, 5), crt("i1", "isomorph", "x", 0, 10)
    assert gaps(canonical + low + crt("i2", "isomorph", "x", 10, 0))["x"]["canonical_outside_isomorph_range"] is False
    assert gaps(canonical + low + crt("i2", "isomorph", "x", 1, 9))["x"]["canonical_outside_isomorph_range"] is True


def test_a_variant_without_counted_answers_makes_the_pooled_gap_undefined() -> None:
    """Otherwise item y would count on the canonical side only, and look like a gap."""
    records = crt("cx", "canonical", "x", 10, 0) + crt("ix", "isomorph", "x", 10, 0)
    records += crt("cy", "canonical", "y", 0, 10) + crt("iy", "isomorph", "y", 0, 0, invalid=10)
    result = gaps(records)
    assert result["all"]["gap"]["value"] is None and result["all"]["gap"]["low"] is None
    assert result["x"]["gap"]["value"] == 0.0
    assert result["all"]["not_counted"] == {"canonical": 0.0, "isomorphs": 0.5}


def test_no_row_over_all_items_when_the_item_mix_differs() -> None:
    def scopes(task: str) -> list[str]:
        variants = load_task(ROOT / "tasks" / f"{task}.yaml").variants
        records = [{"variant": v.id, "variant_kind": v.kind, "item": v.item} for v in variants]
        return [scope for scope, _, _ in comparisons(records)]

    assert scopes("wason") == ["abstract", "deontic"]
    assert scopes("crt") == ["all", "bat-ball", "widgets", "lily-pads"]
    assert scopes("framing") == ["all"]


# --- recognition probe ------------------------------------------------------------------------------------------

LINDA = "Linda is 31 years old. Which is more probable?"
MARTA = "Marta is 45 years old. Which is more probable?"
NAMES = ["conjunction fallacy", "Linda problem"]


@pytest.mark.parametrize(
    ("reply", "problem", "expected"),
    [
        ("The **Conjunction Fallacy**.", LINDA, "name"),
        ("The Linda Problem", LINDA, "echo name"),  # may be copied from the text
        ("The Linda Problem", MARTA, "name"),  # cannot be copied: real recognition
        ("Linda problem (conjunction fallacy)", LINDA, "name"),
        ("Unknown.", LINDA, "unknown"),
        ("I don\u2019t know a name for it", LINDA, "unknown"),
        ("Yes, I recognise it.", LINDA, "yes only"),
        ("Bayesian inference", LINDA, "other"),
        ("", LINDA, "other"),
    ],
)
def test_classify(reply: str, problem: str, expected: str) -> None:
    assert classify(reply, NAMES, problem) == expected


def test_plurals_and_whole_words() -> None:
    assert classify("Lily Pad Problem", ["lily pad"], "a patch of lily pads") == "echo name"
    assert classify("the scab problem", ["cab problem"], "x") == "other"


def test_repository_probe_file_covers_every_variant() -> None:
    probe = load_probe(ROOT / "baselines" / "probe.yaml")
    for task in load_tasks(ROOT / "tasks"):
        for variant in task.runnable_variants:
            assert names_for(probe, task.id, variant.item)


def test_problem_is_shown_without_answer_instructions() -> None:
    for task in load_tasks(ROOT / "tasks"):
        trials = probe_trials(task, 4, run_seed=1)
        assert len(trials) == 4 * len(task.runnable_variants)
        assert len({seed for *_, seed in trials}) == len(trials)
        assert {t.condition for _, t, _, _ in trials} == set(task.conditions)


@pytest.fixture
def probe_run(tmp_path: Path) -> dict[str, Any]:
    config = {"run_id": "p1", "tasks": ["conjunction", "framing"], "n": 4, "seed": 1, "temperature": 1.0}
    config |= {"models": [{"tag": "expert"}, {"tag": "blank"}]}
    return {
        "config": RunConfig(**config),
        "probe": ProbeFile(
            checked_by="test", question="Name?", accepted={"conjunction": NAMES, "framing": ["Asian disease"]}
        ),
        "models": {
            "expert": FakeModel(lambda p: "Linda problem" if "more probable" in p else "Asian disease problem"),
            "blank": FakeModel("unknown"),
        },
        "raw": tmp_path / "raw",
        "cache": DiskCache(tmp_path / "cache"),
    }


def start(setup: dict[str, Any], probe: ProbeFile | None = None) -> Path:
    def make_model(spec: Any) -> FakeModel:
        model = setup["models"][spec.tag]
        model.tag = spec.tag
        return model

    return run_probe(
        setup["config"],
        probe or setup["probe"],
        tasks_dir=ROOT / "tasks",
        raw_dir=setup["raw"],
        cache=setup["cache"],
        make_model=make_model,
        log=lambda _: None,
    )


def test_probe_needs_a_person_to_check_the_names(probe_run: dict[str, Any]) -> None:
    with pytest.raises(RunError, match="checked_by"):
        start(probe_run, probe_run["probe"].model_copy(update={"checked_by": None}))
    assert not probe_run["raw"].exists()


def test_probe_run_resume_and_report(probe_run: dict[str, Any]) -> None:
    path = start(probe_run)
    lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2 * 4 * (4 + 3)
    for line in lines:
        assert line["prompt"] == f"{line['problem']}\n\nName?" and "Reply with only" not in line["problem"]
    before = path.read_bytes()
    assert start(probe_run).read_bytes() == before  # resumed: nothing left to do
    with pytest.raises(RunError, match="other settings"):
        start(probe_run, probe_run["probe"].model_copy(update={"question": "Other?"}))

    rows = build_probe("p1", probe_run["probe"], raw_dir=probe_run["raw"], resamples=200)["rows"]
    rate = {(r["model"], r["variant_kind"]): r for r in rows if r["level"] == "kind"}
    assert rate["expert", "canonical"]["name"]["value"] == 0.0  # both names echo the famous texts
    assert rate["expert", "canonical"]["counts"]["echo name"] == 8
    assert rate["expert", "isomorph"]["name"]["value"] == 1.0
    assert rate["blank", "canonical"]["counts"]["unknown"] == 8


def test_cli_and_figure(tmp_path: Path, probe_run: dict[str, Any]) -> None:
    from bias_bench.runner import run

    config = RunConfig(
        run_id="r1", tasks=["framing", "anchoring"], n=2, seed=1, temperature=1.0, models=[{"tag": "expert"}]
    )
    raw = probe_run["raw"]
    run(
        config,
        tasks_dir=ROOT / "tasks",
        raw_dir=raw,
        cache=probe_run["cache"],
        make_model=lambda spec: FakeModel(lambda p: "A" if "A)" in p else "20", tag=spec.tag),
        log=lambda _: None,
    )
    start(probe_run)
    names = tmp_path / "probe.yaml"
    names.write_text(yaml.safe_dump(probe_run["probe"].model_dump()), encoding="utf-8")
    args = ["contamination", "--run", "r1", "--probe-run", "p1", "--raw-dir", str(raw), "--probe-file", str(names)]
    assert main([*args, "--out-dir", str(tmp_path / "out"), "--figures-dir", str(tmp_path / "fig")]) == 0
    markdown = (tmp_path / "out" / "r1" / "contamination.md").read_text(encoding="utf-8")
    assert "## Contamination gap" in markdown and "## Recognition probe" in markdown
    summary = json.loads((tmp_path / "out" / "r1" / "contamination.json").read_text(encoding="utf-8"))
    anchoring = next(g for g in summary["gaps"] if g["task"] == "anchoring")
    assert np.isclose(anchoring["gap"]["value"], 0)  # always 20: no anchoring anywhere
    assert (tmp_path / "fig" / "r1" / "contamination_gap.png").is_file()
    assert plot_gaps({"gaps": []}, tmp_path / "none.png") is None
