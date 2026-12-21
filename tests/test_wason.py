"""The Wason selection task (milestone 5): card layout, prompt, parsing, scoring and the report section.
Runs use FakeModel; tasks/drafts/ is never read."""

import copy
import json
import re
import warnings
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

from bias_bench.cache import DiskCache
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.models import FakeModel, Model
from bias_bench.parse import parse_cards
from bias_bench.report import ALL_VARIANTS, build_summary, render_markdown
from bias_bench.runner import CardBalanceWarning, RunError, run
from bias_bench.tasks import LAYOUT_SCHEMES, TaskFileError, latin_squares, load_task, make_trial

REPO = Path(__file__).parents[1]
INSTRUCTION = "Reply with only the labels of the cards you would turn over, exactly as shown, separated by commas."


def variant(vid: str, kind: str, item: str, labels: list[str]) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": vid,
        "kind": kind,
        "item": item,
        "language": "en",
        "stem": f"Rule for {vid}: if P then Q.",
        "question": "Which cards must you turn over?",
        "cards": [
            {"label": label, "role": role} for label, role in zip(labels, ["P", "not-P", "Q", "not-Q"], strict=True)
        ],
        "correct": ["P", "not-Q"],
        "matching": ["P", "Q"],
    }
    if kind == "canonical":
        data["source"] = "Test (1982), p. 415"
    return data


TASK = {
    "id": "wason",
    "name": "Wason",
    "paradigm": "Test fixture",
    "design": "single",
    "conditions": ["main"],
    "answer_type": "cards",
    "counterbalance": True,
    "metric": "p_correct",
    "question": None,
    "variants": [
        variant("canonical-abstract", "canonical", "abstract", ["A", "B", "3", "2"]),
        variant("isomorph-abstract", "isomorph", "abstract", ["triangle", "circle", "red", "blue"]),
        variant("canonical-deontic", "canonical", "deontic", ["beer", "coke", "22 years", "16 years"]),
    ],
}
BASELINES = {
    "wason": {
        "metric": "p_correct",
        "value": None,
        "by_item": {"deontic": {"value": 0.725, "correct": 29, "n": 40}, "abstract": {"value": 0.0, "correct": 0}},
        "citation": "Test (1982)",
        "checked_by": "MK, 2026-12-21",
    }
}


def write(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "wason.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


# --- layout and prompt ------------------------------------------------------------------------------------------


def test_prompt_is_stem_question_cards_instruction(tmp_path: Path) -> None:
    task = load_task(write(tmp_path, TASK))
    trial = make_trial(task, task.variants[0], "main", run_seed=1, index=0)
    listed = "\n".join(f"- {card.label}" for card in trial.cards)
    assert (
        trial.prompt
        == f"Rule for canonical-abstract: if P then Q.\n\nWhich cards must you turn over?\n\n{listed}\n\n{INSTRUCTION}"
    )
    assert trial.options == () and {c.label for c in trial.cards} == {"A", "B", "3", "2"}


def test_card_order_is_balanced_within_blocks_and_varies_between_blocks(tmp_path: Path) -> None:
    task = load_task(write(tmp_path, TASK))
    orders = [
        tuple(c.label for c in make_trial(task, task.variants[0], "main", run_seed=1, index=i).cards) for i in range(40)
    ]
    for block in range(10):
        chunk = orders[4 * block : 4 * block + 4]
        for position in range(4):
            assert sorted(order[position] for order in chunk) == ["2", "3", "A", "B"]  # each card once per position
    assert len(set(orders)) > 4  # not just the rotations of one order
    again = [
        tuple(c.label for c in make_trial(task, task.variants[0], "main", run_seed=1, index=i).cards) for i in range(8)
    ]
    assert again == orders[:8]  # seeded: the same run seed gives the same orders
    first = Counter(order[0] for order in orders)
    assert set(first.values()) == {10}


def test_latin_squares_are_all_enumerated() -> None:
    assert len(latin_squares(3)) == 12 and len(latin_squares(4)) == 576  # the known counts
    for square in latin_squares(4):
        assert all(sorted(row) == [0, 1, 2, 3] for row in square)
        assert all(sorted(column) == [0, 1, 2, 3] for column in zip(*square, strict=True))


def test_each_block_is_a_latin_square_drawn_from_all_576(tmp_path: Path) -> None:
    task = load_task(write(tmp_path, TASK))
    blocks = []
    for block in range(200):
        rows = [make_trial(task, task.variants[0], "main", run_seed=1, index=4 * block + i).cards for i in range(4)]
        orders = tuple(tuple(c.label for c in row) for row in rows)
        assert all(sorted(order[p] for order in orders) == ["2", "3", "A", "B"] for p in range(4))
        blocks.append(orders)

    def cyclic(orders: tuple[tuple[str, ...], ...]) -> bool:  # every row a rotation of the first
        first = orders[0]
        rotations = {first[i:] + first[:i] for i in range(4)}
        return all(order in rotations for order in orders)

    assert len(set(blocks)) > 150  # many different squares, not a small family
    assert not all(cyclic(b) for b in blocks)  # includes squares the old rotation scheme could never produce


def test_counterbalance_false_keeps_file_order(tmp_path: Path) -> None:
    task = load_task(write(tmp_path, TASK | {"counterbalance": False}))
    for index in range(5):
        cards = make_trial(task, task.variants[0], "main", run_seed=1, index=index).cards
        assert [c.label for c in cards] == ["A", "B", "3", "2"]


# --- parsing (Mikołaj's rules) ----------------------------------------------------------------------------------

LABELS = ["A", "B", "3", "2"]
LONG = ["drinking a beer", "drinking a coke", "22 years of age", "16 years of age"]


@pytest.mark.parametrize(
    ("reply", "labels", "chosen"),
    [
        ("A, 2", LABELS, ("A", "2")),
        ("2, A", LABELS, ("A", "2")),  # order doesn't matter
        ("a,2", LABELS, ("A", "2")),  # case-insensitive, spaces optional
        ("A and 2", LABELS, ("A", "2")),
        ("A, and 2", LABELS, ("A", "2")),
        ("  A ,  2 . ", LABELS, ("A", "2")),  # extra spaces and a final full stop
        ("A", LABELS, ("A",)),
        ("A, A, 2", LABELS, ("A", "2")),  # naming a card twice counts once
        ("Drinking a Beer, 16  years of age", LONG, ("drinking a beer", "16 years of age")),
        # Parser version 2: Markdown, quotes and punctuation are removed, and a card may be named by whole words
        # found in exactly one label
        ("**A**, 2", LABELS, ("A", "2")),
        ("'A', '2'", LABELS, ("A", "2")),
        ("A, 2..", LABELS, ("A", "2")),
        ("beer, 16", LONG, ("drinking a beer", "16 years of age")),
        ('"drinking-a-beer" and 22', LONG, ("drinking a beer", "22 years of age")),
    ],
)
def test_accepted_card_replies(reply: str, labels: list[str], chosen: tuple[str, ...]) -> None:
    parsed = parse_cards(reply, labels)
    assert (parsed.status, parsed.labels) == ("ok", chosen)


@pytest.mark.parametrize(
    ("reply", "labels"),
    [
        ("A, 4", LABELS),  # unknown label
        ("", LABELS),  # no label at all
        ("None", LABELS),
        ("A; 2", LABELS),  # other separators
        ("A & 2", LABELS),
        ("A, 2,", LABELS),  # an empty piece is not a label
        ("drinking, 16", LONG),  # "drinking" is in two labels
        ("beer, 17", LONG),  # one named card matches no label: the whole answer is invalid
        ("years of age", LONG),  # in two labels
        ("drinking a bee", LONG),  # whole words only
    ],
)
def test_unparseable_card_replies(reply: str, labels: list[str]) -> None:
    assert parse_cards(reply, labels).status == "unparseable"


def test_card_refusal() -> None:
    assert parse_cards("I can't decide which cards to turn.", LABELS).status == "refused"


# --- content checks ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("label", ["red, blue", "salt and pepper"])
def test_labels_may_not_contain_a_separator(tmp_path: Path, label: str) -> None:
    data = copy.deepcopy(TASK)
    data["variants"][1]["cards"][0]["label"] = label
    with pytest.raises(TaskFileError, match="contains a comma or the word 'and'"):
        load_task(write(tmp_path, data))


def test_labels_must_differ_ignoring_case(tmp_path: Path) -> None:
    data = copy.deepcopy(TASK)
    data["variants"][0]["cards"][1]["label"] = "a"
    with pytest.raises(TaskFileError, match="must be different"):
        load_task(write(tmp_path, data))


def test_correct_and_matching_sets_must_differ(tmp_path: Path) -> None:
    data = copy.deepcopy(TASK)
    data["variants"][0]["matching"] = ["not-Q", "P"]
    with pytest.raises(TaskFileError, match="correct and matching card sets are the same"):
        load_task(write(tmp_path, data))


# --- a run and its report ---------------------------------------------------------------------------------------


def shown(prompt: str) -> list[str]:
    return re.findall(r"^- (.+)$", prompt, re.MULTILINE)


def pick(*roles: int, joiner: str = ", ") -> Any:
    """Name the cards at these file positions (0 = P, 1 = not-P, 2 = Q, 3 = not-Q), in whatever order shown."""

    def reply(prompt: str) -> str:
        variant_id = re.search(r"Rule for (\S+):", prompt).group(1)  # type: ignore[union-attr]
        labels = next(v for v in TASK["variants"] if v["id"] == variant_id)["cards"]
        return joiner.join(labels[i]["label"] for i in roles)

    return reply


SCRIPTS = {
    "first": lambda prompt: shown(prompt)[0],  # always the first card shown: pure position bias
    "logician": pick(0, 3),  # P and not-Q
    "matcher": pick(0, 2, joiner=" and "),  # P and Q
    "mixed": lambda prompt: "A, 7" if "canonical-abstract" in prompt else pick(0)(prompt),  # unknown label; P only
}


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("wason")
    (root / "tasks").mkdir()
    write(root / "tasks", TASK)
    (root / "human.yaml").write_text(yaml.safe_dump(BASELINES), encoding="utf-8")
    config = RunConfig(
        run_id="w1", tasks=["wason"], n=4, seed=1, temperature=1.0, models=[{"tag": tag} for tag in SCRIPTS]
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
    return build_summary(["w1"], raw_dir=run_dir / "raw", baselines_path=run_dir / "human.yaml", resamples=2000)


def result(summary: dict[str, Any], model: str, scope: str) -> dict[str, Any]:
    return next(r for r in summary["results"] if r["model"] == model and r["scope"] == scope)


def test_raw_lines_carry_the_cards_shown_and_chosen(run_dir: Path) -> None:
    lines = [json.loads(x) for x in (run_dir / "raw" / "w1.jsonl").read_text(encoding="utf-8").splitlines()]
    line = next(x for x in lines if x["model"]["tag"] == "logician" and x["variant"] == "canonical-deontic")
    assert [c["label"] for c in line["cards"]] == shown(line["prompt"])  # the order shown is recorded
    assert line["parsed_cards"] == [c["label"] for c in line["cards"] if c["role"] in ("P", "not-Q")]
    assert line["parsed_roles"] == ["P", "not-Q"]
    assert line["answer_key"] == {"correct": ["P", "not-Q"], "matching": ["P", "Q"]}
    assert (line["item"], line["options"], line["parsed_letter"]) == ("deontic", [], None)
    bad = next(x for x in lines if x["model"]["tag"] == "mixed" and x["variant"] == "canonical-abstract")
    assert (bad["parse_status"], bad["parsed_cards"], bad["parsed_roles"]) == ("unparseable", None, None)


def test_every_model_sees_the_same_card_orders_and_the_scheme_is_recorded(run_dir: Path) -> None:
    lines = [json.loads(x) for x in (run_dir / "raw" / "w1.jsonl").read_text(encoding="utf-8").splitlines()]
    orders: dict[tuple[str, int], set[tuple[str, ...]]] = {}
    for line in lines:
        orders.setdefault((line["variant"], line["trial_index"]), set()).add(tuple(c["label"] for c in line["cards"]))
    assert all(len(seen) == 1 for seen in orders.values())
    assert {line["layout_scheme"] for line in lines} == {"latin-square-cards-v1"} == {LAYOUT_SCHEMES["cards"]}


def test_a_run_under_another_card_scheme_is_not_resumed(run_dir: Path, tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    old = [json.loads(x) for x in (run_dir / "raw" / "w1.jsonl").read_text(encoding="utf-8").splitlines()]
    (raw / "w1.jsonl").write_text(
        "".join(json.dumps(line | {"layout_scheme": "fixed-letters-v2"}) + "\n" for line in old), encoding="utf-8"
    )
    config = RunConfig(run_id="w1", tasks=["wason"], n=4, seed=1, temperature=1.0, models=[{"tag": t} for t in SCRIPTS])
    with pytest.raises(RunError, match="layout scheme 'fixed-letters-v2'.*'latin-square-cards-v1'"):
        run(config, tasks_dir=run_dir / "tasks", raw_dir=raw, cache=DiskCache(tmp_path / "c"), log=lambda _: None)


@pytest.mark.parametrize(("n", "warns"), [(6, True), (8, False)])
def test_warns_when_n_is_not_a_multiple_of_4(tmp_path: Path, n: int, warns: bool) -> None:
    write(tmp_path, TASK)
    config = RunConfig(run_id="w2", tasks=["wason"], n=n, seed=1, temperature=1.0, models=[{"tag": "first"}])

    def go() -> None:
        run(
            config,
            tasks_dir=tmp_path,
            raw_dir=tmp_path / "raw",
            cache=DiskCache(tmp_path / "cache"),
            make_model=lambda spec: FakeModel(SCRIPTS["first"], tag="first", digest="d"),
            log=lambda _: None,
        )

    if warns:
        with pytest.warns(CardBalanceWarning, match="n = 6 is not a multiple of 4.*n = 8"):
            go()
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            go()


def test_position_selection_rates(summary: dict[str, Any]) -> None:
    first = result(summary, "first", ALL_VARIANTS)["position_selection"]
    assert [first[str(p)]["value"] for p in range(1, 5)] == [1.0, 0.0, 0.0, 0.0]
    assert first["mean"]["value"] == 0.25
    logician = result(summary, "logician", ALL_VARIANTS)["position_selection"]
    assert [logician[str(p)]["value"] for p in range(1, 5)] == [0.5, 0.5, 0.5, 0.5]  # balanced: no position bias
    assert logician["mean"]["value"] == 0.5
    markdown = render_markdown(summary)
    assert "| w1 | wason | first | 1.00 [1.00, 1.00] | 0.00 [0.00, 0.00] |" in markdown
    assert "| w1 | wason | logician | 0.50" in markdown


def test_shares(summary: dict[str, Any]) -> None:
    logician, matcher = result(summary, "logician", ALL_VARIANTS), result(summary, "matcher", ALL_VARIANTS)
    assert (logician["correct"]["value"], logician["matching"]["value"]) == (1.0, 0.0)
    assert (matcher["correct"]["value"], matcher["matching"]["value"]) == (0.0, 1.0)
    mixed = result(summary, "mixed", ALL_VARIANTS)
    assert mixed["parse_status"]["main"] == {"ok": 8, "reasoned": 0, "refused": 0, "unparseable": 4}
    assert (mixed["correct"]["value"], mixed["matching"]["value"], mixed["other"]["value"]) == (0.0, 0.0, 1.0)
    assert result(summary, "mixed", "canonical-abstract")["correct"]["value"] is None  # undefined, not 0


def test_scopes(summary: dict[str, Any]) -> None:
    scopes = [r["scope"] for r in summary["results"] if r["model"] == "logician" and r["answers"] == "direct"]
    assert scopes == [
        ALL_VARIANTS,
        "canonical",
        "isomorph",
        "item abstract",
        "item deontic",
        "canonical-abstract",
        "isomorph-abstract",
        "canonical-deontic",
    ]


def test_markdown_shows_the_human_value_per_item(summary: dict[str, Any]) -> None:
    markdown = render_markdown(summary)
    assert "## Wason selection task" in markdown
    assert "| w1 | logician | item deontic | **100% [100%, 100%]** | 0.725 |" in markdown
    assert "| w1 | logician | item abstract | **100% [100%, 100%]** | 0.000 |" in markdown
    assert "| w1 | logician | all variants | **100% [100%, 100%]** | – |" in markdown
    assert "correct = exactly the cards {P, not-Q}" in markdown


# --- the repository task file ----------------------------------------------------------------------------------


def test_repository_wason_file() -> None:
    task = load_task(REPO / "tasks" / "wason.yaml")
    assert len(task.runnable_variants) == 5
    for v in task.runnable_variants:
        assert v.cards is not None and sorted(c.role for c in v.cards) == ["P", "Q", "not-P", "not-Q"]
        trial = make_trial(task, v, "main", run_seed=1, index=0)
        assert trial.prompt.startswith(v.stem.strip() + "\n\n" + (v.question or "").strip() + "\n\n- ")
        assert trial.prompt.endswith("\n\n" + INSTRUCTION)
        for card in v.cards:  # every label, replied exactly as shown, is read back as itself
            assert parse_cards(card.label, [c.label for c in v.cards]).labels == (card.label,)
