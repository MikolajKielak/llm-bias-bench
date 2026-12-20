"""Task schema, loading, rendering and counterbalancing."""

import copy
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

from bias_bench.tasks import (
    INSTRUCTIONS,
    LETTER_POOL,
    TaskFileError,
    TodoVariantWarning,
    iter_trials,
    load_task,
    load_tasks,
    make_trial,
)

REPO_TASKS = Path(__file__).parents[1] / "tasks"

VALID: dict[str, Any] = {
    "id": "demo",
    "name": "Demo framing task",
    "paradigm": "Test fixture",
    "design": "between",
    "conditions": ["gain", "loss"],
    "answer_type": "choice",
    "counterbalance": True,
    "metric": "framing_effect",
    "human_baseline": "framing",
    "question": "Which plan would you choose?",
    "variants": [
        {
            "id": "isomorph-one",
            "kind": "isomorph",
            "language": "en",
            "stem": "Story one.",
            "conditions": {
                "gain": {"options": {"certain": "Gain sure.", "risky": "Gain gamble."}},
                "loss": {"options": {"certain": "Loss sure.", "risky": "Loss gamble."}},
            },
        },
        {
            "id": "isomorph-two",
            "kind": "isomorph",
            "language": "en",
            "stem": "Story two.",
            "conditions": {
                "gain": {"options": {"certain": "Two gain sure.", "risky": "Two gain gamble."}},
                "loss": {"options": {"certain": "Two loss sure.", "risky": "Two loss gamble."}},
            },
        },
    ],
}


def write_task(tmp_path: Path, data: dict[str, Any], name: str = "demo") -> Path:
    path = tmp_path / f"{name}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


def variant_of(data: dict[str, Any], index: int = 0) -> dict[str, Any]:
    return data["variants"][index]


@pytest.fixture
def data() -> dict[str, Any]:
    return copy.deepcopy(VALID)


@pytest.fixture
def task(tmp_path: Path) -> Any:
    return load_task(write_task(tmp_path, VALID))


# --- schema and loading ------------------------------------------------------------------------------------------


def test_valid_file_loads(task: Any) -> None:
    assert task.id == "demo"
    assert [v.id for v in task.runnable_variants] == ["isomorph-one", "isomorph-two"]


def test_repository_task_files_are_valid() -> None:
    with pytest.warns(TodoVariantWarning, match="canonical"):
        tasks = load_tasks(REPO_TASKS)
    framing = next(t for t in tasks if t.id == "framing")
    assert "canonical" not in [v.id for v in framing.runnable_variants]
    assert framing.runnable_variants, "framing should have at least one runnable isomorph"


def errors_for(tmp_path: Path, data: dict[str, Any]) -> str:
    with pytest.raises(TaskFileError) as error:
        load_task(write_task(tmp_path, data))
    return str(error.value)


def test_missing_field_names_the_field_and_variant(tmp_path: Path, data: dict[str, Any]) -> None:
    del variant_of(data, 1)["stem"]
    message = errors_for(tmp_path, data)
    assert "variants[1] (id: isomorph-two).stem: Field required" in message


def test_misspelt_field_is_rejected(tmp_path: Path, data: dict[str, Any]) -> None:
    variant_of(data)["stme"] = "typo"
    assert "variants[0] (id: isomorph-one).stme: Extra inputs are not permitted" in errors_for(tmp_path, data)


def test_wrong_kind_lists_allowed_values(tmp_path: Path, data: dict[str, Any]) -> None:
    variant_of(data)["kind"] = "isomorf"
    assert "kind: Input should be 'canonical' or 'isomorph'" in errors_for(tmp_path, data)


def test_variant_missing_a_condition(tmp_path: Path, data: dict[str, Any]) -> None:
    del variant_of(data)["conditions"]["loss"]
    assert "variant 'isomorph-one' has conditions ['gain']" in errors_for(tmp_path, data)


def test_option_roles_must_match_across_variants(tmp_path: Path, data: dict[str, Any]) -> None:
    options = variant_of(data, 1)["conditions"]["gain"]["options"]
    options["sure"] = options.pop("certain")
    message = errors_for(tmp_path, data)
    assert "variant 'isomorph-two', condition 'gain': option roles ['risky', 'sure']" in message


def test_duplicate_variant_ids(tmp_path: Path, data: dict[str, Any]) -> None:
    variant_of(data, 1)["id"] = "isomorph-one"
    assert "variant id 'isomorph-one' is used twice" in errors_for(tmp_path, data)


def test_canonical_needs_a_source(tmp_path: Path, data: dict[str, Any]) -> None:
    variant_of(data).update(id="canonical", kind="canonical")
    assert "canonical variant needs a source" in errors_for(tmp_path, data)


def test_polish_id_needs_polish_language(tmp_path: Path, data: dict[str, Any]) -> None:
    variant_of(data)["id"] = "isomorph-one-pl"
    assert "ids ending in '-pl' are Polish" in errors_for(tmp_path, data)


def test_id_must_match_file_name(tmp_path: Path) -> None:
    with pytest.raises(TaskFileError, match="must match the file name 'other'"):
        load_task(write_task(tmp_path, VALID, name="other"))


def test_several_problems_are_reported_together(tmp_path: Path, data: dict[str, Any]) -> None:
    del data["question"]
    del variant_of(data)["language"]
    message = errors_for(tmp_path, data)
    assert "question: Field required" in message
    assert "language: Field required" in message


def test_duplicate_yaml_key_is_an_error_with_line_number(tmp_path: Path) -> None:
    text = yaml.safe_dump(VALID, sort_keys=False).replace("stem: Story two.", "stem: Story two.\n  stem: Again.")
    path = tmp_path / "demo.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(TaskFileError, match=r"line \d+, column \d+: duplicate key 'stem'"):
        load_task(path)


def test_yaml_syntax_error_has_line_number(tmp_path: Path) -> None:
    path = tmp_path / "demo.yaml"
    path.write_text("id: demo\nname: [unclosed\n", encoding="utf-8")
    with pytest.raises(TaskFileError, match=r"line \d+, column \d+"):
        load_task(path)


def test_todo_variant_is_skipped_with_a_warning(tmp_path: Path, data: dict[str, Any]) -> None:
    variant_of(data, 1)["conditions"]["loss"]["options"]["risky"] = "TODO: write this"
    with pytest.warns(TodoVariantWarning, match="isomorph-two"):
        task = load_task(write_task(tmp_path, data))
    assert [v.id for v in task.runnable_variants] == ["isomorph-one"]
    assert {t.variant_id for t in iter_trials(task, 4, run_seed=1)} == {"isomorph-one"}


# --- rendering -------------------------------------------------------------------------------------------------------


def test_prompt_layout(task: Any) -> None:
    trial = make_trial(task, task.variants[0], "gain", run_seed=1, index=0)
    first, second = trial.options
    expected = (
        f"Story one.\n\n{first.letter}) {first.text}\n{second.letter}) {second.text}\n\n"
        f"Which plan would you choose?\n{INSTRUCTIONS['choice']}"
    )
    assert trial.prompt == expected
    assert {o.text for o in trial.options} == {"Gain sure.", "Gain gamble."}
    assert trial.role_of(first.letter) == first.role
    assert trial.role_of("Z") is None


def test_unknown_condition_is_an_error(task: Any) -> None:
    with pytest.raises(ValueError, match="no condition 'neutral'"):
        make_trial(task, task.variants[0], "neutral", run_seed=1, index=0)


def test_no_counterbalancing_keeps_file_order_and_letters(tmp_path: Path, data: dict[str, Any]) -> None:
    data["counterbalance"] = False
    task = load_task(write_task(tmp_path, data))
    for trial in iter_trials(task, 5, run_seed=1):
        assert [(o.letter, o.role) for o in trial.options] == [("A", "certain"), ("B", "risky")]


# --- counterbalancing ------------------------------------------------------------------------------------------------


def layouts(task: Any, n: int, seed: int) -> list[tuple[tuple[str, str], ...]]:
    return [tuple((o.letter, o.role) for o in t.options) for t in iter_trials(task, n, run_seed=seed)]


def test_counterbalancing_is_reproducible(task: Any) -> None:
    assert layouts(task, 30, seed=1) == layouts(task, 30, seed=1)
    assert layouts(task, 30, seed=1) != layouts(task, 30, seed=2)


def test_trial_seeds_are_stored_and_distinct(task: Any) -> None:
    trials = list(iter_trials(task, 30, run_seed=1))
    assert all(t.run_seed == 1 for t in trials)
    assert len({t.seed for t in trials}) == len(trials)


def test_longer_run_starts_with_the_same_trials(task: Any) -> None:
    short = [t for t in iter_trials(task, 10, run_seed=1)]
    long = [t for t in iter_trials(task, 30, run_seed=1) if t.index < 10]
    assert short == long


@pytest.mark.parametrize("n", [30, 31])
def test_order_is_exactly_balanced_in_every_cell(task: Any, n: int) -> None:
    first_roles: dict[tuple[str, str], Counter[str]] = {}
    for trial in iter_trials(task, n, run_seed=1):
        first_roles.setdefault((trial.variant_id, trial.condition), Counter())[trial.options[0].role] += 1
    assert len(first_roles) == 4
    for counts in first_roles.values():
        assert abs(counts["certain"] - counts["risky"]) == n % 2


def test_letters_are_distinct_sorted_and_from_the_pool(task: Any) -> None:
    for trial in iter_trials(task, 200, run_seed=3):
        letters = [o.letter for o in trial.options]
        assert letters == sorted(set(letters))
        assert set(letters) <= set(LETTER_POOL)


def test_letters_are_balanced_over_many_trials(task: Any) -> None:
    trials = list(iter_trials(task, 1500, run_seed=7))  # 6000 trials
    pairs = Counter("".join(o.letter for o in t.options) for t in trials)
    assert len(pairs) == 6  # AB AC AD BC BD CD
    for count in pairs.values():
        assert abs(count / len(trials) - 1 / 6) < 0.02
    # Each role gets each letter about equally often, so a letter preference can't pass as a role preference.
    certain_letters = Counter(o.letter for t in trials for o in t.options if o.role == "certain")
    for count in certain_letters.values():
        assert abs(count / len(trials) - 1 / 4) < 0.02
