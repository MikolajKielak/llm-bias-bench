"""Number answers (milestone 5): the parser, the raw records, the base-rate report section and the task file.
Runs use FakeModel; tasks/drafts/ is never read."""

import json
import warnings
from pathlib import Path
from typing import Any

import pytest
import yaml

from bias_bench import metrics, stats
from bias_bench.cache import DiskCache
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.models import FakeModel, Model
from bias_bench.parse import parse_number
from bias_bench.report import POOLED, build_summary, render_markdown
from bias_bench.runner import run
from bias_bench.tasks import load_task, make_trial

REPO = Path(__file__).parents[1]

# --- parsing (the rules Mikołaj decided) ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "value"),
    [
        ("41", 41),
        ("41.4", 41.4),
        ("41%", 41),
        (" 41 % \n", 41),
        ("0.41", 41),
        ("0.414", 41.4),
        ("0", 0),
        ("100", 100),
        ("**41%**", 41),  # parser version 2: Markdown emphasis is removed first
        ("41\\%", 41),  # and a LaTeX \% is a %
    ],
)
def test_accepted_percent_replies(reply: str, value: float) -> None:
    parsed = parse_number(reply, "percent")
    assert parsed.status == "ok" and parsed.value == pytest.approx(value)


def test_proportions_only_strictly_between_0_and_1_without_a_percent_sign() -> None:
    assert parse_number("0.41%", "percent").value == pytest.approx(0.41)  # an explicit % is taken at its word
    assert parse_number("1", "percent").value == 1  # "1" is 1%, not 100%
    assert parse_number("1.0", "percent").value == 1


@pytest.mark.parametrize(
    "reply",
    ["141", "100.5", "about 41", "41 percent", "41,4", "-5", ".41", "41 or 42", "", "B", "41%.", "41..", "141."],
)
def test_everything_else_is_unparseable(reply: str) -> None:
    assert parse_number(reply, "percent").status == "unparseable"


@pytest.mark.parametrize(("reply", "value"), [("41.", 41), ("53.", 53), ("41.4.", 41.4), ("0.41.", 41)])
def test_a_bare_number_may_end_in_one_full_stop(reply: str, value: float) -> None:
    parsed = parse_number(reply, "percent")
    assert parsed.status == "ok" and parsed.answer_class == "direct" and parsed.value == pytest.approx(value)


def test_a_full_stop_after_a_unit_or_a_dollar_amount_is_still_unparseable() -> None:
    assert parse_number("5 cents.", "cents").status == "unparseable"
    assert parse_number("$0.05.", "cents").status == "unparseable"
    assert parse_number("5.", "cents").value == 5
    assert parse_number("The ball costs 5 cents.", "cents").status == "unparseable"


@pytest.mark.parametrize("last", ["### ✅ Answer: **25%**", "**25%** ✅", "⚠️ 25%", "25%\n\n✅"])
def test_decorative_emojis_are_ignored(last: str) -> None:
    parsed = parse_number(f"Let me work it out.\n\n{last}", "percent")
    assert (parsed.answer_class, parsed.value) == ("reasoned", 25)


@pytest.mark.parametrize("reply", ["❌ 25%", "25% ✗", "🚫 25%", "➖25%", "2➄%", "The answer is about 25% ✅"])
def test_emojis_with_a_meaning_and_sentences_stay_unparseable(reply: str) -> None:
    assert parse_number(reply, "percent").status == "unparseable"


def test_refusals_are_counted_separately() -> None:
    assert parse_number("I can't estimate that.", "percent").status == "refused"


def test_other_units_have_no_percent_rules() -> None:
    assert parse_number("10", "minutes").value == 10
    assert parse_number("0.5", "minutes").value == 0.5  # the proportion rule is for percent (and cents) only
    assert parse_number("10%", "minutes").status == "unparseable"
    assert parse_number("150", "minutes").value == 150  # the 0-100 limit is for percent only


def test_percent_takes_no_unit_word_or_dollar_sign() -> None:
    assert parse_number("41 percent", "percent").status == "unparseable"  # as confirmed for base rate
    assert parse_number("$41", "percent").status == "unparseable"


# --- the near rule and the median --------------------------------------------------------------------------------


def test_near_is_within_5_points_boundaries_included() -> None:
    assert metrics.BASE_RATE_TOLERANCE == 5
    assert metrics.near(46.4, 41.4) and metrics.near(36.4, 41.4)
    assert not metrics.near(46.5, 41.4) and not metrics.near(36.3, 41.4)


def test_bootstrap_median() -> None:
    estimate = stats.bootstrap_median([40] * 10 + [80] * 11, resamples=2000, seed=1)
    assert estimate.value == 80
    assert estimate.low == 40 and estimate.high == 80
    assert stats.bootstrap_median([], resamples=100).as_dict() == {
        "value": None,
        "low": None,
        "high": None,
        "undefined": 100,
    }
    same = (
        stats.bootstrap_median([1.0, 2, 3, 4], resamples=500, seed=7),
        stats.bootstrap_median([1.0, 2, 3, 4], resamples=500, seed=7),
    )
    assert same[0] == same[1]


# --- a run and its report ---------------------------------------------------------------------------------------


def item(name: str, base: int, accuracy: int, normative: float) -> dict[str, Any]:
    return {
        "id": f"isomorph-{name}",
        "kind": "isomorph",
        "language": "en",
        "stem": f"{name}: {100 - base}% common, {base}% rare; the witness is right {accuracy}% of the time.",
        "question": f"What is the probability that the {name} was rare?",
        "normative": normative,
        "neglect": accuracy,
    }


TASK = {
    "id": "base_rate",
    "name": "Base rate",
    "paradigm": "Test fixture",
    "design": "single",
    "conditions": ["main"],
    "answer_type": "number",
    "unit": "percent",
    "metric": "base_rate_scores",
    "question": "What is the probability, in percent?",
    "variants": [item("cab", 15, 80, 41.4), item("bag", 10, 75, 25.0)],
}
BASELINES = {"base_rate": {"metric": "median_estimate", "value": 80, "normative": 41.4, "citation": "Test (1982)"}}


def answers(cab: str, bag: str) -> Any:
    return lambda prompt: cab if "the cab was rare" in prompt else bag


SCRIPTS = {
    "bayes": answers("41.4", "25%"),
    "neglect": answers("80", "0.75"),  # 0.75 is read as 75%
    "edge": answers("46.4", "25%."),  # on the boundary (near); a full stop after "%" is unparseable
}


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("base_rate")
    (root / "tasks").mkdir()
    (root / "tasks" / "base_rate.yaml").write_text(yaml.safe_dump(TASK), encoding="utf-8")
    (root / "human.yaml").write_text(yaml.safe_dump(BASELINES), encoding="utf-8")
    config = RunConfig(
        run_id="b1", tasks=["base_rate"], n=6, seed=1, temperature=1.0, models=[{"tag": tag} for tag in SCRIPTS]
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


@pytest.fixture(scope="module")
def summary(run_dir: Path) -> dict[str, Any]:
    return build_summary(["b1"], raw_dir=run_dir / "raw", baselines_path=run_dir / "human.yaml", resamples=2000)


def result(summary: dict[str, Any], model: str, scope: str = POOLED) -> dict[str, Any]:
    return next(r for r in summary["results"] if r["model"] == model and r["scope"] == scope)


def test_raw_lines_carry_the_parsed_number_and_the_answer_key(run_dir: Path) -> None:
    lines = [json.loads(x) for x in (run_dir / "raw" / "b1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 3 * 2 * 6
    line = next(x for x in lines if x["model"]["tag"] == "neglect" and x["variant"] == "isomorph-bag")
    assert line["prompt"].endswith("the bag was rare?\nReply with only the number, as a percentage.")
    assert (line["answer_type"], line["unit"], line["options"]) == ("number", "percent", [])
    assert (line["response"], line["parse_status"], line["parsed_value"]) == ("0.75", "ok", 75.0)
    assert line["answer_key"] == {"normative": 25.0, "neglect": 75}
    assert line["parsed_letter"] is None and line["parsed_role"] is None
    assert len({x["trial_seed"] for x in lines if x["model"]["tag"] == "bayes"}) == 12  # every trial its own seed


def test_shares_pool_across_items_with_different_answers(summary: dict[str, Any]) -> None:
    bayes, neglect = result(summary, "bayes"), result(summary, "neglect")
    assert (bayes["near_normative"]["value"], bayes["near_neglect"]["value"]) == (1.0, 0.0)
    assert (neglect["near_normative"]["value"], neglect["near_neglect"]["value"]) == (0.0, 1.0)
    assert bayes["median"] is None and bayes["distribution"] is None  # no pooled median across different items


def test_per_variant_median_distribution_and_invalid_answers(summary: dict[str, Any]) -> None:
    cab = result(summary, "edge", "isomorph-cab")
    assert cab["median"]["value"] == 46.4 and cab["distribution"] == [[46.4, 6]]
    assert cab["near_normative"]["value"] == 1.0  # 46.4 is exactly 5 points from 41.4
    bag = result(summary, "edge", "isomorph-bag")
    assert bag["parse_status"]["main"] == {"ok": 0, "reasoned": 0, "refused": 0, "unparseable": 6}
    assert bag["median"]["value"] is None and bag["near_normative"]["value"] is None  # undefined, not 0
    assert bag["invalid_rate"]["main"]["value"] == 1.0
    assert result(summary, "edge")["invalid_rate"]["main"]["value"] == 0.5


def test_markdown_section(summary: dict[str, Any]) -> None:
    markdown = render_markdown(summary)
    assert "## Base-rate neglect" in markdown
    assert "| b1 | bayes | isomorph-cab | 41.4 / 80 | **41.4 [41.4, 41.4]** | – | 100% [100%, 100%] |" in markdown
    assert "| b1 | bayes | pooled isomorphs | per item | – |" in markdown
    assert "- b1, neglect, isomorph-bag: 75 ×6" in markdown
    assert "- b1, edge, isomorph-bag: no valid answers" in markdown
    assert "within ±5 percentage points" in markdown
    assert "Position-bias" not in markdown  # number tasks have no options


def test_primary_view_counts_reasoned_answers(tmp_path: Path, run_dir: Path) -> None:
    """Base rate only: reasoned answers count in the primary view, and direct-only is the secondary view."""
    raw = tmp_path / "raw"
    raw.mkdir()
    lines = [json.loads(x) for x in (run_dir / "raw" / "b1.jsonl").read_text(encoding="utf-8").splitlines()]
    chosen = [
        x | {"response": f"Let me work it out.\n\n{x['response']}"} for x in lines if x["model"]["tag"] == "bayes"
    ]
    (raw / "b1.jsonl").write_text("".join(json.dumps(x) + "\n" for x in chosen), encoding="utf-8")
    summary = build_summary(["b1"], raw_dir=raw, baselines_path=run_dir / "human.yaml", resamples=200)
    rows = [r for r in summary["results"] if r["scope"] == POOLED]
    assert [(r["answers"], r["primary"]) for r in rows] == [("direct+reasoned", True), ("direct", False)]
    assert rows[0]["near_normative"]["value"] == 1.0
    assert rows[1]["near_normative"]["value"] is None and rows[1]["parse_status"]["main"]["reasoned"] == 12
    primary, secondary = render_markdown(summary).split("## Secondary:")
    assert "isomorph-cab | 41.4 / 80 | **41.4 [41.4, 41.4]**" in primary
    assert "isomorph-cab | 41.4 / 80 | **n/a**" in secondary


# --- the repository task file ----------------------------------------------------------------------------------


def test_repository_base_rate_file_is_complete_and_renders() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # no variant may be skipped
        task = load_task(REPO / "tasks" / "base_rate.yaml")
    ids = [v.id for v in task.runnable_variants]
    assert ids == ["canonical", "isomorph-bikes", "isomorph-warblers", "isomorph-suitcase"]
    for variant in task.runnable_variants:
        prompt = make_trial(task, variant, "main", run_seed=1, index=0).prompt
        assert prompt.endswith("?\nReply with only the number, as a percentage.")
        assert "e.g." not in prompt.lower() and "for example" not in prompt.lower()
