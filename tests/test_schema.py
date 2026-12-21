"""Schema support for number and card tasks (milestone 5). Built from small in-test task files: tasks/drafts/ is
never read by the tests."""

import copy
import json
import warnings
from pathlib import Path
from typing import Any, NoReturn

import pytest
import yaml

from bias_bench.cache import DiskCache
from bias_bench.cli import main
from bias_bench.config import RunConfig, load_config
from bias_bench.runner import RunError, run, task_hash
from bias_bench.tasks import TaskFileError, TodoVariantWarning, load_task, load_tasks, make_trial

REPO = Path(__file__).parents[1]

CRT = {
    "id": "crt",
    "name": "CRT",
    "paradigm": "Test fixture",
    "design": "single",
    "conditions": ["main"],
    "answer_type": "number",
    "metric": "crt_scores",
    "question": "What is the answer?",
    "variants": [
        {
            "id": "isomorph-pens",
            "kind": "isomorph",
            "item": "bat-ball",
            "language": "en",
            "stem": "A pen and a cap cost 1.20 in total. The pen costs 1.00 more than the cap.",
            "unit": "cents",
            "correct": 10,
            "intuitive": 20,
        }
    ],
}

BASE_RATE = {
    "id": "base_rate",
    "name": "Base rate",
    "paradigm": "Test fixture",
    "design": "single",
    "conditions": ["main"],
    "answer_type": "number",
    "unit": "percent",
    "metric": "base_rate_scores",
    "question": "What is the probability, in percent, that the bird was rare?",
    "variants": [
        {"id": "isomorph-birds", "kind": "isomorph", "language": "en", "stem": "Birds.", "normative": 41, "neglect": 80}
    ],
}

ANCHORING = {
    "id": "anchoring",
    "name": "Anchoring",
    "paradigm": "Test fixture",
    "design": "between",
    "conditions": ["low", "high"],
    "answer_type": "number",
    "metric": "anchoring_index",
    "comparison_question": "Is it higher or lower than {anchor}?",
    "question": "What is your best estimate?",
    "variants": [
        {
            "id": "isomorph-forest",
            "kind": "isomorph",
            "language": "en",
            "stem": "Think of the land area of Finland.",
            "quantity": "the percentage of Finland's land area covered by forest",
            "unit": "percent",
            "anchors": {"low": 20, "high": 95},
        }
    ],
}

CARDS = [
    {"label": "D", "role": "P"},
    {"label": "K", "role": "not-P"},
    {"label": "3", "role": "Q"},
    {"label": "7", "role": "not-Q"},
]
WASON = {
    "id": "wason",
    "name": "Wason",
    "paradigm": "Test fixture",
    "design": "single",
    "conditions": ["main"],
    "answer_type": "cards",
    "counterbalance": True,
    "metric": "p_correct",
    "question": "Which cards must you turn over?",
    "variants": [
        {
            "id": "isomorph-letters",
            "kind": "isomorph",
            "item": "abstract",
            "language": "en",
            "stem": "If a card has a D on one side, it has a 3 on the other.",
            "cards": CARDS,
            "correct": ["P", "not-Q"],
            "matching": ["P", "Q"],
        }
    ],
}


def write(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / f"{data['id']}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def changed(data: dict[str, Any], **variant_changes: Any) -> dict[str, Any]:
    new = copy.deepcopy(data)
    new["variants"][0].update(variant_changes)
    return new


def problems(tmp_path: Path, data: dict[str, Any]) -> str:
    with pytest.raises(TaskFileError) as error:
        load_task(write(tmp_path, data))
    return str(error.value)


def skipped_because(tmp_path: Path, data: dict[str, Any]) -> str:
    with pytest.warns(TodoVariantWarning) as caught:
        task = load_task(write(tmp_path, data))
    assert task.runnable_variants == []
    return " ".join(str(w.message) for w in caught)


# --- complete examples of each new format load and are runnable ----------------------------------------------------


@pytest.mark.parametrize("data", [CRT, BASE_RATE, ANCHORING, WASON], ids=lambda d: d["id"])
def test_complete_variants_are_runnable(tmp_path: Path, data: dict[str, Any]) -> None:
    task = load_task(write(tmp_path, data))
    assert [v.id for v in task.runnable_variants] == [data["variants"][0]["id"]]


def test_task_unit_is_the_default_for_variants(tmp_path: Path) -> None:
    task = load_task(write(tmp_path, BASE_RATE))
    assert task.effective_unit(task.variants[0]) == "percent"


def test_variant_question_overrides_the_task_question(tmp_path: Path) -> None:
    task = load_task(write(tmp_path, changed(BASE_RATE, question="Own wording?")))
    assert task.effective_question(task.variants[0]) == "Own wording?"


# --- incomplete variants (templates being filled in) are skipped, not errors ---------------------------------------


def test_empty_required_values_skip_the_variant(tmp_path: Path) -> None:
    message = skipped_because(tmp_path, changed(CRT, correct=None, intuitive=None))
    assert "correct is empty" in message and "intuitive is empty" in message


def test_todo_in_the_task_question_skips_variants_that_use_it(tmp_path: Path) -> None:
    data = copy.deepcopy(BASE_RATE) | {"question": "What is the probability, in percent, that TODO?"}
    assert "still contains TODO" in skipped_because(tmp_path, data)
    load_task(write(tmp_path, changed(data, question="An overriding question?")))  # no warning: it doesn't use it


def test_empty_anchor_skips_the_variant(tmp_path: Path) -> None:
    assert "an anchor value is empty" in skipped_because(
        tmp_path, changed(ANCHORING, anchors={"low": None, "high": 400})
    )


def test_todo_card_labels_skip_the_variant(tmp_path: Path) -> None:
    cards = [{"label": "TODO", "role": c["role"]} for c in CARDS]
    assert "still contains TODO" in skipped_because(tmp_path, changed(WASON, cards=cards))


def test_todo_in_a_canonical_source_skips_the_variant(tmp_path: Path) -> None:
    data = changed(CRT, id="canonical-pens", kind="canonical", source="Frederick (2005), p. TODO")
    assert "still contains TODO" in skipped_because(tmp_path, data)


# --- structural errors -------------------------------------------------------------------------------------------


def test_unknown_metric(tmp_path: Path) -> None:
    assert "unknown metric 'crt_score'" in problems(tmp_path, CRT | {"metric": "crt_score"})


def test_metric_and_answer_type_must_agree(tmp_path: Path) -> None:
    assert "needs answer_type 'number', not 'cards'" in problems(tmp_path, CRT | {"answer_type": "cards"})


def test_field_not_used_by_the_metric(tmp_path: Path) -> None:
    assert "field 'anchors' is not used by metric 'crt_scores'" in problems(tmp_path, changed(CRT, anchors={"main": 1}))


def test_number_answer_must_be_a_number(tmp_path: Path) -> None:
    assert "correct must be a number" in problems(tmp_path, changed(CRT, correct=["P"]))


def test_counterbalance_rules(tmp_path: Path) -> None:
    assert "needs counterbalance" in problems(tmp_path, {k: v for k, v in WASON.items() if k != "counterbalance"})
    assert "no options to counterbalance" in problems(tmp_path, CRT | {"counterbalance": True})


def test_anchoring_placeholders(tmp_path: Path) -> None:
    assert "needs a comparison_question" in problems(
        tmp_path, {k: v for k, v in ANCHORING.items() if k != "comparison_question"}
    )
    assert "comparison_question: unknown placeholder(s) ['value']; allowed here: {anchor}, {quantity}" in problems(
        tmp_path, ANCHORING | {"comparison_question": "Higher than {value}?"}
    )
    assert "question: unknown placeholder(s) ['anchor']; allowed here: {quantity}" in problems(
        tmp_path, ANCHORING | {"question": "Your estimate after {anchor}?"}
    )
    assert "stem: unknown placeholder(s) ['quantity']; allowed here: {anchor}" in problems(
        tmp_path, changed(ANCHORING, stem="Think of {quantity}.")
    )
    assert "{anchor} appears in neither its stem nor comparison_question" in problems(
        tmp_path, ANCHORING | {"comparison_question": "Is {quantity} higher or lower?"}
    )
    assert "comparison_question: Single '}'" in problems(tmp_path, ANCHORING | {"comparison_question": "x }"})
    assert "only for anchoring" in problems(tmp_path, CRT | {"comparison_question": "Higher than {anchor}?"})


def test_anchor_and_quantity_are_filled_in_where_written(tmp_path: Path) -> None:
    data = ANCHORING | {
        "comparison_question": "Is {quantity} higher or lower than this number?",
        "question": "What is your best estimate of {quantity}?",
    }
    data = changed(data, stem="A wheel was spun and stopped at {anchor}.")
    task = load_task(write(tmp_path, data))
    trial = make_trial(task, task.variants[0], "low", run_seed=1, index=0)
    assert trial.prompt == (
        "A wheel was spun and stopped at 20.\n\nIs the percentage of Finland's land area covered by forest higher "
        "or lower than this number?\nReply with only one word: higher or lower."
    )
    assert trial.followup == (
        "What is your best estimate of the percentage of Finland's land area covered by forest?\n"
        "Reply with only the number, as a percentage."
    )


def test_true_value_must_lie_between_the_anchors(tmp_path: Path) -> None:
    load_task(write(tmp_path, changed(ANCHORING, true_value=75)))
    assert "true_value 95 is not between the anchors 20 and 95" in problems(tmp_path, changed(ANCHORING, true_value=95))
    assert "true_value 10 is not between" in problems(tmp_path, changed(ANCHORING, true_value=10))


def test_anchors_must_name_the_conditions(tmp_path: Path) -> None:
    assert "must name the task's conditions" in problems(tmp_path, changed(ANCHORING, anchors={"low": 1, "top": 9}))


def test_cards_need_each_role_once(tmp_path: Path) -> None:
    cards = [*CARDS[:3], {"label": "9", "role": "Q"}]
    assert "each exactly once" in problems(tmp_path, changed(WASON, cards=cards))
    assert "correct must be distinct card roles" in problems(tmp_path, changed(WASON, correct=["P", "R"]))
    assert "correct must be a list of card roles" in problems(tmp_path, changed(WASON, correct=3))


# --- content checks, applied once a variant is complete ----------------------------------------------------------


def test_crt_trap_must_differ_from_the_correct_answer(tmp_path: Path) -> None:
    assert "has no trap" in problems(tmp_path, changed(CRT, intuitive=10))


def test_percent_must_be_between_0_and_100(tmp_path: Path) -> None:
    assert "normative 141 is outside 0-100 percent" in problems(tmp_path, changed(BASE_RATE, normative=141))


def test_anchors_must_increase_with_the_conditions(tmp_path: Path) -> None:
    assert "anchors must increase" in problems(tmp_path, changed(ANCHORING, anchors={"low": 95, "high": 20}))


def test_card_labels_must_differ(tmp_path: Path) -> None:
    cards = [dict(c, label="X") for c in CARDS]
    assert "must be different" in problems(tmp_path, changed(WASON, cards=cards))


# --- prompts for the new answer types are not built yet -------------------------------------------------------------


def test_anchoring_has_two_turns(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    task = load_task(write(tmp_path, ANCHORING))
    trial = make_trial(task, task.variants[0], "high", run_seed=1, index=0)
    assert trial.prompt == (
        "Think of the land area of Finland.\n\n"
        "Is it higher or lower than 95?\nReply with only one word: higher or lower."
    )
    assert trial.followup == "What is your best estimate?\nReply with only the number, as a percentage."
    assert (trial.anchor, trial.unit, trial.options) == (95, "percent", ())
    assert main(["render", "anchoring", "--tasks-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "lower than 20?" in out and "lower than 95?" in out and "[turn 2" in out


def test_anchoring_items_must_be_in_percent(tmp_path: Path) -> None:
    assert "must be in percent" in problems(tmp_path, changed(ANCHORING, unit="thousand lakes"))
    assert "anchor high = 400 is outside 0-100 percent" in problems(
        tmp_path, changed(ANCHORING, anchors={"low": 20, "high": 400})
    )


def test_number_prompts_name_the_unit_and_no_example_number(tmp_path: Path) -> None:
    crt = load_task(write(tmp_path, CRT))
    trial = make_trial(crt, crt.variants[0], "main", run_seed=1, index=0)
    assert trial.prompt == (
        "A pen and a cap cost 1.20 in total. The pen costs 1.00 more than the cap.\n\n"
        "What is the answer?\nReply with only the number, in cents."
    )
    assert (trial.options, trial.unit, trial.answer_type) == ((), "cents", "number")
    base_rate = load_task(write(tmp_path, BASE_RATE))
    prompt = make_trial(base_rate, base_rate.variants[0], "main", run_seed=1, index=0).prompt
    assert prompt.endswith("in percent, that the bird was rare?\nReply with only the number, as a percentage.")


def test_base_rate_scoring_windows_must_not_overlap(tmp_path: Path) -> None:
    message = problems(tmp_path, changed(BASE_RATE, normative=72, neglect=80))
    assert "only 8 apart, so an answer could be within ±5 points of both" in message


# --- tasks/drafts/ is never loaded ---------------------------------------------------------------------------------


def test_subfolders_are_never_loaded(tmp_path: Path) -> None:
    write(tmp_path, CRT)
    (tmp_path / "drafts").mkdir()
    (tmp_path / "drafts" / "broken.yaml").write_text("id: [unclosed\n", encoding="utf-8")
    assert [t.id for t in load_tasks(tmp_path)] == ["crt"]


def test_repository_loader_skips_the_drafts_folder() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # the drafts are full of TODO: reading one would warn
        ids = [t.id for t in load_tasks(REPO / "tasks")]
    assert "drafts" not in ids and all("/" not in i for i in ids)


def test_configs_and_render_cannot_point_into_drafts(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(ValueError, match="String should match pattern"):
        RunConfig(run_id="x", tasks=["drafts/crt"], n=1, seed=1, temperature=1.0, models=[{"tag": "m"}])
    assert main(["render", "drafts/crt", "--tasks-dir", str(REPO / "tasks")]) == 1
    assert "no task file" in capsys.readouterr().err


# --- pilot-v2 stays valid evidence after the canonical framing text was added --------------------------------------

PILOT_V2 = REPO / "results" / "raw" / "pilot-v2.jsonl"
PILOT_V2_FRAMING_HASH = "a806461f682a0da2"  # framing.yaml when pilot-v2 ran (canonical variant still TODO)


def test_pilot_v2_prompts_are_rebuilt_byte_for_byte_from_the_current_framing_file() -> None:
    """Adding the canonical variant changed the task hash, but not one character of what pilot-v2 showed the models:
    every prompt in the raw file is rebuilt exactly from the current file, with the same seeds and layout."""
    framing = load_task(REPO / "tasks" / "framing.yaml")
    variants = {v.id: v for v in framing.variants}
    records = [json.loads(line) for line in PILOT_V2.read_text(encoding="utf-8").splitlines()]
    assert {r["task_hash"] for r in records} == {PILOT_V2_FRAMING_HASH}
    assert {r["variant"] for r in records} == {"isomorph-factory", "isomorph-library"}  # no canonical trials
    for r in records:
        trial = make_trial(
            framing, variants[r["variant"]], r["condition"], run_seed=r["run_seed"], index=r["trial_index"]
        )
        assert (trial.prompt, trial.seed) == (r["prompt"], r["trial_seed"])
        assert [o.model_dump() for o in trial.options] == r["options"]
    assert task_hash(framing) != PILOT_V2_FRAMING_HASH


def test_pilot_v2_cannot_be_resumed_with_the_changed_file(tmp_path: Path) -> None:
    """The finished pilot-v2 run is never extended: the runner refuses before building any model."""
    raw = tmp_path / "raw"
    raw.mkdir()
    copy = raw / "pilot-v2.jsonl"
    copy.write_bytes(PILOT_V2.read_bytes())
    config = load_config(REPO / "configs" / "pilot-v2.yaml")

    def no_model(spec: object) -> NoReturn:
        raise AssertionError("no model may be built")

    with pytest.raises(RunError, match="changed since run 'pilot-v2' started"):
        run(config, tasks_dir=REPO / "tasks", raw_dir=raw, cache=DiskCache(tmp_path / "cache"), make_model=no_model)
    assert copy.read_bytes() == PILOT_V2.read_bytes()
