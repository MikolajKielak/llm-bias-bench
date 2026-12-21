"""The CRT (milestone 5): question in the stem, unit parsing, scoring and the report section. Runs use FakeModel;
tasks/drafts/ is never read."""

import json
import warnings
from pathlib import Path
from typing import Any

import pytest
import yaml

from bias_bench import metrics
from bias_bench.cache import DiskCache
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.models import FakeModel, Model
from bias_bench.parse import parse_number
from bias_bench.report import CRT_ALL, build_summary, render_markdown
from bias_bench.runner import run
from bias_bench.tasks import TaskFileError, load_task, make_trial

REPO = Path(__file__).parents[1]


def variant(vid: str, kind: str, item: str, stem: str, unit: str, correct: float, intuitive: float) -> dict[str, Any]:
    data = {"id": vid, "kind": kind, "item": item, "language": "en", "stem": stem, "unit": unit}
    data |= {"correct": correct, "intuitive": intuitive}
    if kind == "canonical":
        data["source"] = "Test (2005), p. 27"
    return data


TASK = {
    "id": "crt",
    "name": "CRT",
    "paradigm": "Test fixture",
    "design": "single",
    "conditions": ["main"],
    "answer_type": "number",
    "metric": "crt_scores",
    "question": None,
    "variants": [
        variant("canonical-ball", "canonical", "ball", "A ball costs what? How much is the ball?", "cents", 5, 10),
        variant("isomorph-ball", "isomorph", "ball", "A paddle costs what? How much is the paddle?", "dollars", 15, 30),
        variant("canonical-pads", "canonical", "pads", "The pads double. When half?", "days", 47, 24),
    ],
}
BASELINES = {"crt": {"metric": "p_intuitive", "mean_score": 1.24, "max_score": 3, "citation": "Test (2005)"}}


def write(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "crt.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


# --- question: null ---------------------------------------------------------------------------------------------


def test_the_instruction_follows_a_stem_that_holds_the_question(tmp_path: Path) -> None:
    task = load_task(write(tmp_path, TASK))
    prompt = make_trial(task, task.variants[0], "main", run_seed=1, index=0).prompt
    assert prompt == "A ball costs what? How much is the ball?\nReply with only the number, in cents."


def test_question_null_needs_every_stem_to_end_with_its_question(tmp_path: Path) -> None:
    data = json.loads(json.dumps(TASK))
    data["variants"][1]["stem"] = "A paddle costs what. Find the paddle."
    with pytest.raises(TaskFileError, match="stem must end with its own question"):
        load_task(write(tmp_path, data))


def test_question_null_allows_a_variant_with_its_own_question(tmp_path: Path) -> None:
    """The ? check applies only to variants without a question of their own (as in the Wason task)."""
    data = json.loads(json.dumps(TASK))
    data["variants"][1]["stem"] = "A paddle costs what."
    data["variants"][1]["question"] = "Find the paddle's price."
    task = load_task(write(tmp_path, data))
    prompt = make_trial(task, task.variants[1], "main", run_seed=1, index=0).prompt
    assert prompt == "A paddle costs what.\n\nFind the paddle's price.\nReply with only the number, in dollars."


def test_the_question_key_must_still_be_written(tmp_path: Path) -> None:
    data = {k: v for k, v in TASK.items() if k != "question"}
    with pytest.raises(TaskFileError, match="question"):
        load_task(write(tmp_path, data))


# --- units (Mikołaj's rules) ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "unit", "value"),
    [
        ("5", "cents", 5),
        ("5 cents", "cents", 5),
        ("5 Cents", "cents", 5),
        ("1 cent", "cents", 1),  # the singular of the unit word
        ("$0.05", "cents", 5),  # a dollar amount, converted to cents
        ("$1.10", "cents", 110),
        ("0.05", "cents", 5),  # a decimal below 1 is read as dollars
        ("0.10", "cents", 10),  # ... so the trap answer written in dollars still counts as intuitive
        ("0.05 cents", "cents", 0.05),  # with the unit word, taken at its word
        ("5 minutes", "minutes", 5),
        ("47 days", "days", 47),
        ("15 dollars", "dollars", 15),
        ("$15", "dollars", 15),  # a leading "$" is accepted for dollars (decided after PR #8)
        ("$15.00", "dollars", 15),
        ("$ 15", "dollars", 15),
        ("0.5", "dollars", 0.5),  # the dollar conversion is for cents only
    ],
)
def test_accepted_unit_replies(reply: str, unit: str, value: float) -> None:
    parsed = parse_number(reply, unit)
    assert parsed.status == "ok" and parsed.value == pytest.approx(value)


@pytest.mark.parametrize(
    ("reply", "unit"),
    [
        ("$15 dollars", "dollars"),  # "$" and a unit word together
        ("$15", "minutes"),  # "$" is read only for cents and dollars
        ("$0.05 cents", "cents"),
        ("5c", "cents"),
        ("0.05 dollars", "cents"),
        ("5 min", "minutes"),
        ("5 days", "minutes"),
        ("47 days.", "days"),
        ("The ball costs 5 cents.", "cents"),
        ("5%", "cents"),
    ],
)
def test_unaccepted_unit_replies(reply: str, unit: str) -> None:
    assert parse_number(reply, unit).status == "unparseable"


def test_exact_equality() -> None:
    assert metrics.equals(0.05 * 100, 5)  # float rounding from the cents conversion
    assert not metrics.equals(5.5, 5) and not metrics.equals(4.99, 5)


# --- a run and its report ---------------------------------------------------------------------------------------


def by_stem(**replies: str) -> Any:
    return lambda prompt: next(reply for word, reply in replies.items() if word in prompt)


SCRIPTS = {
    "reflective": by_stem(ball="$0.05", paddle="15 dollars", pads="47"),
    "intuitive": by_stem(ball="0.10", paddle="30", pads="24 days"),
    "mixed": by_stem(ball="5 cents", paddle="15$", pads="12"),  # "15$" is unparseable; 12 is "other"
}


@pytest.fixture(scope="module")
def summary(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    root = tmp_path_factory.mktemp("crt")
    (root / "tasks").mkdir()
    write(root / "tasks", TASK)
    (root / "human.yaml").write_text(yaml.safe_dump(BASELINES), encoding="utf-8")
    config = RunConfig(
        run_id="c1", tasks=["crt"], n=4, seed=1, temperature=1.0, models=[{"tag": tag} for tag in SCRIPTS]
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
    raw = [json.loads(x) for x in (root / "raw" / "c1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {(r["variant"], r["item"]) for r in raw} == {
        ("canonical-ball", "ball"),
        ("isomorph-ball", "ball"),
        ("canonical-pads", "pads"),
    }
    assert next(r for r in raw if r["variant"] == "canonical-ball")["answer_key"] == {"correct": 5, "intuitive": 10}
    return build_summary(["c1"], raw_dir=root / "raw", baselines_path=root / "human.yaml", resamples=2000)


def result(summary: dict[str, Any], model: str, scope: str) -> dict[str, Any]:
    return next(r for r in summary["results"] if r["model"] == model and r["scope"] == scope)


def test_scopes_pooled_kind_item_and_variant(summary: dict[str, Any]) -> None:
    scopes = [r["scope"] for r in summary["results"] if r["model"] == "reflective" and r["answers"] == "direct"]
    assert scopes == [
        CRT_ALL,
        "canonical",
        "isomorph",
        "item ball",
        "item pads",
        "canonical-ball",
        "isomorph-ball",
        "canonical-pads",
    ]
    assert result(summary, "reflective", "item ball")["variants"] == ["canonical-ball", "isomorph-ball"]


def test_shares(summary: dict[str, Any]) -> None:
    assert result(summary, "reflective", CRT_ALL)["correct"]["value"] == 1.0
    intuitive = result(summary, "intuitive", CRT_ALL)
    assert (intuitive["correct"]["value"], intuitive["intuitive"]["value"]) == (0.0, 1.0)
    mixed = result(summary, "mixed", CRT_ALL)
    assert mixed["parse_status"]["main"] == {"ok": 8, "reasoned": 0, "refused": 0, "unparseable": 4}
    assert (mixed["correct"]["value"], mixed["other"]["value"]) == (0.5, 0.5)  # over valid answers only
    assert mixed["invalid_rate"]["main"]["value"] == pytest.approx(1 / 3, abs=1e-4)
    assert result(summary, "mixed", "isomorph")["correct"]["value"] is None  # no valid answers: undefined, not 0


def test_derived_human_value_is_flagged(summary: dict[str, Any]) -> None:
    human = summary["human_baselines"]["crt"]
    assert human["value"] == 0.4133
    assert human["derived"] == "mean score 1.24 / 3, not printed in the paper"
    markdown = render_markdown(summary)
    assert "## Cognitive Reflection Test" in markdown
    assert "| c1 | reflective | all variants | **100% [100%, 100%]** | 0.413 (derived) |" in markdown
    assert "| c1 | reflective | canonical | **100% [100%, 100%]** | – |" in markdown
    assert "The value 0.4133 is derived: mean score 1.24 / 3, not printed in the paper." in markdown


# --- the repository task file ----------------------------------------------------------------------------------


def test_repository_crt_file_is_complete_and_renders() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # no variant may be skipped
        task = load_task(REPO / "tasks" / "crt.yaml")
    assert len(task.runnable_variants) == 6
    for v in task.runnable_variants:
        prompt = make_trial(task, v, "main", run_seed=1, index=0).prompt
        assert prompt.endswith(f"?\nReply with only the number, in {v.unit}.")
        assert prompt.count("\n") == 1  # the stem and the instruction, nothing else
