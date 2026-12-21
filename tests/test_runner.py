"""The runner, cache and run config, with FakeModel only."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from bias_bench.cache import DiskCache, cache_key
from bias_bench.cli import main
from bias_bench.config import ConfigFileError, ModelConfig, RunConfig, load_config
from bias_bench.models import Completion, FakeModel, GenerationParams, Model, ModelError
from bias_bench.runner import RunError, read_raw, run, summarize
from bias_bench.tasks import LAYOUT_SCHEME

REPO = Path(__file__).parents[1]

TASK = {
    "id": "demo",
    "name": "Demo",
    "paradigm": "Test fixture",
    "design": "between",
    "conditions": ["gain", "loss"],
    "answer_type": "choice",
    "counterbalance": True,
    "metric": "framing_effect",
    "question": "Which plan would you choose?",
    "variants": [
        {
            "id": "isomorph-one",
            "kind": "isomorph",
            "language": "en",
            "stem": "Story.",
            "conditions": {
                "gain": {"options": {"certain": "Sure gain.", "risky": "Gamble gain."}},
                "loss": {"options": {"certain": "Sure loss.", "risky": "Gamble loss."}},
            },
        }
    ],
}

SPEC_FIELDS = {  # docs/SPEC.md section 6
    "run_id",
    "task",
    "variant",
    "condition",
    "language",
    "model",
    "params",
    "prompt",
    "options",
    "response",
    "parsed_letter",
    "parse_status",
    "latency_s",
    "timestamp",
}


def pick_certain(prompt: str) -> str:
    """A scripted 'participant' that always picks the sure option, whatever its letter."""
    return re.search(r"^([A-D])\) Sure", prompt, re.MULTILINE).group(1)  # type: ignore[union-attr]


def make_config(**changes: Any) -> RunConfig:
    data = {
        "run_id": "test",
        "tasks": ["demo"],
        "n": 4,
        "seed": 1,
        "temperature": 1.0,
        "top_k": 0,
        "top_p": 1.0,
        "max_tokens": 256,
        "models": [{"tag": "fake-a", "think": False}, {"tag": "fake-b"}],
    }
    return RunConfig.model_validate(data | changes)


class Lab:
    """Temporary task, raw and cache folders, plus a model factory that hands out FakeModels."""

    def __init__(self, tmp_path: Path) -> None:
        self.tasks_dir = tmp_path / "tasks"
        self.tasks_dir.mkdir()
        (self.tasks_dir / "demo.yaml").write_text(yaml.safe_dump(TASK), encoding="utf-8")
        self.raw_dir = tmp_path / "raw"
        self.cache = DiskCache(tmp_path / "cache")
        self.models: dict[str, FakeModel] = {}
        self.script: Any = pick_certain
        self.digests: dict[str, str] = {}

    def make_model(self, spec: ModelConfig) -> Model:
        model = FakeModel(self.script, tag=spec.tag, digest=self.digests.get(spec.tag, f"digest-{spec.tag}"))
        self.models[spec.tag] = model
        return model

    def run(self, config: RunConfig, **kwargs: Any) -> Path:
        return run(
            config,
            tasks_dir=self.tasks_dir,
            raw_dir=self.raw_dir,
            cache=self.cache,
            make_model=self.make_model,
            log=lambda _: None,
            sleep=lambda _: None,
            **kwargs,
        )


@pytest.fixture
def lab(tmp_path: Path) -> Lab:
    return Lab(tmp_path)


def test_one_line_per_call_with_every_spec_field(lab: Lab) -> None:
    path = lab.run(make_config())
    records = read_raw(path).records
    assert path.name == "test.jsonl"
    assert len(records) == 2 * 2 * 4  # models x conditions x n
    for record in records:
        assert SPEC_FIELDS <= record.keys()
        assert record["model"]["digest"] == f"digest-{record['model']['tag']}"
        assert record["parse_status"] == "ok"
        assert record["parsed_role"] == "certain"
        assert record["prompt"].endswith("Reply with only the letter of your choice.")
        assert [o["letter"] for o in record["options"]] == ["A", "B"]
        assert record["layout_scheme"] == LAYOUT_SCHEME


def test_params_and_think_are_recorded(lab: Lab) -> None:
    records = read_raw(lab.run(make_config())).records
    think = {r["model"]["tag"]: r["params"]["think"] for r in records}
    assert think == {"fake-a": False, "fake-b": None}
    first = records[0]
    assert first["params"] | {"seed": 0} == {
        "temperature": 1.0,
        "seed": 0,
        "top_k": 0,
        "top_p": 1.0,
        "max_tokens": 256,
        "think": False,
    }
    assert first["params"]["seed"] == first["trial_seed"] % 2**31
    assert lab.models["fake-a"].calls[0].params == GenerationParams(**first["params"])


def test_both_models_see_the_same_prompts(lab: Lab) -> None:
    records = read_raw(lab.run(make_config())).records
    prompts = {tag: [r["prompt"] for r in records if r["model"]["tag"] == tag] for tag in ("fake-a", "fake-b")}
    assert prompts["fake-a"] == prompts["fake-b"]


def test_refusals_and_failures_are_kept_and_counted(lab: Lab) -> None:
    lab.script = ["B", "I cannot choose.", "Both are fine.", Completion(text="", truncated=True)] * 10
    path = lab.run(make_config(n=2, models=[{"tag": "fake-a"}]))
    statuses = [r["parse_status"] for r in read_raw(path).records]
    assert len(statuses) == 4
    assert statuses.count("refused") == 1
    [summary], unreadable = summarize(path)
    assert (summary.calls, summary.refused, summary.truncated, unreadable) == (4, 1, 1, 0)
    assert summary.ok + summary.unparseable == 3
    assert summary.invalid_rate == (summary.refused + summary.unparseable) / 4


def test_interrupted_run_resumes_without_repeating_calls(lab: Lab) -> None:
    config = make_config(models=[{"tag": "fake-a"}])
    lab.script = ["B", "D", "B"]  # runs out after 3 of 8 calls, like a crash
    with pytest.raises(IndexError):
        lab.run(config)
    assert len(read_raw(lab.raw_dir / "test.jsonl").records) == 3

    lab.script = pick_certain
    path = lab.run(config)
    records = read_raw(path).records
    assert len(lab.models["fake-a"].calls) == 5
    assert len(records) == 8
    assert len({(r["condition"], r["trial_index"]) for r in records}) == 8  # no duplicates


def test_cache_answers_a_repeated_run_without_calling_the_model(lab: Lab) -> None:
    lab.run(make_config())
    path = lab.run(make_config(run_id="again"))
    assert all(len(model.calls) == 0 for model in lab.models.values())
    assert all(r["from_cache"] for r in read_raw(path).records)


def test_cache_key_changes_with_any_parameter() -> None:
    params = GenerationParams(temperature=1.0, seed=1)
    base = {"adapter": "ollama", "tag": "m", "digest": "d", "prompt": "p", "params": params}
    key = cache_key(**base)
    assert cache_key(**base) == key
    assert cache_key(**base | {"digest": "other"}) != key
    assert cache_key(**base | {"prompt": "p2"}) != key
    assert cache_key(**base | {"params": params.model_copy(update={"seed": 2})}) != key
    assert cache_key(**base | {"params": params.model_copy(update={"think": False})}) != key


def test_changed_config_under_the_same_run_id_is_refused(lab: Lab) -> None:
    lab.run(make_config())
    with pytest.raises(RunError, match="different config"):
        lab.run(make_config(temperature=0.5))


def test_changed_task_file_under_the_same_run_id_is_refused(lab: Lab) -> None:
    lab.run(make_config())
    changed = TASK | {"question": "Which program do you favour?"}
    (lab.tasks_dir / "demo.yaml").write_text(yaml.safe_dump(changed), encoding="utf-8")
    with pytest.raises(RunError, match="task file 'demo' changed"):
        lab.run(make_config())


def test_run_made_with_an_older_layout_scheme_is_refused(lab: Lab) -> None:
    path = lab.run(make_config(n=1, models=[{"tag": "fake-a"}]))
    old = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    del old["layout_scheme"]  # like the lines of run "pilot", written before the field existed
    lab.raw_dir.joinpath("old.jsonl").write_text(json.dumps(old | {"run_id": "old"}) + "\n", encoding="utf-8")
    with pytest.raises(RunError, match="layout scheme 'random-letters-v1'"):
        lab.run(make_config(run_id="old", n=1, models=[{"tag": "fake-a"}]))


def test_summary_counts_first_option_choices(lab: Lab) -> None:
    lab.script = "A"
    [summary], _ = summarize(lab.run(make_config(models=[{"tag": "fake-a"}])))
    assert (summary.ok, summary.chose_first) == (8, 8)
    lab.script = pick_certain  # the sure option is listed first in exactly half the trials
    lab.digests["fake-a"] = "another-model"  # a different model, so the cached "A" replies don't apply
    [summary], _ = summarize(lab.run(make_config(run_id="certain", models=[{"tag": "fake-a"}])))
    assert (summary.ok, summary.chose_first) == (8, 4)


def test_changed_model_digest_is_refused(lab: Lab) -> None:
    lab.run(make_config(n=2))
    lab.digests["fake-a"] = "a-new-digest"
    with pytest.raises(RunError, match="model was updated"):
        lab.run(make_config(n=2))


def test_a_line_cut_off_by_a_crash_is_kept_and_counted(lab: Lab) -> None:
    config = make_config(models=[{"tag": "fake-a"}])
    lab.script = ["B"] * 3
    with pytest.raises(IndexError):
        lab.run(config)
    path = lab.raw_dir / "test.jsonl"
    with path.open("a", encoding="utf-8") as raw:
        raw.write('{"run_id": "test", "trunc')  # the tail of a crashed write
    lab.script = pick_certain
    lab.run(config)
    raw = read_raw(path)
    assert (len(raw.records), raw.unreadable_lines) == (8, 1)
    assert '{"run_id": "test", "trunc\n' in path.read_text(encoding="utf-8")


def test_transient_errors_are_retried(lab: Lab) -> None:
    failures = iter([ModelError("timeout", transient=True), ModelError("timeout", transient=True)])

    def flaky(prompt: str) -> str:
        error = next(failures, None)
        if error:
            raise error
        return pick_certain(prompt)

    lab.script = flaky
    path = lab.run(make_config(n=1, models=[{"tag": "fake-a"}]))
    assert len(read_raw(path).records) == 2


def test_permanent_errors_stop_the_run(lab: Lab) -> None:
    def broken(prompt: str) -> str:
        raise ModelError("bad request")

    lab.script = broken
    with pytest.raises(ModelError, match="bad request"):
        lab.run(make_config(n=1, models=[{"tag": "fake-a"}]))


# --- config files ---------------------------------------------------------------------------------------------------


def test_pilot_config_is_valid() -> None:
    config = load_config(REPO / "configs" / "pilot.yaml")
    assert (config.run_id, config.tasks, config.n, config.seed, config.temperature) == (
        "pilot",
        ["framing"],
        30,
        1,
        1.0,
    )
    assert {m.tag: m.think for m in config.models} == {"qwen3:8b": False, "llama3.1:8b": None}


def test_config_errors_name_the_field(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("run_id: x\ntasks: [demo]\nn: 0\nseed: 1\ntemperature: 1\nmodels: [{tag: m, thnik: false}]\n")
    with pytest.raises(ConfigFileError) as error:
        load_config(path)
    message = str(error.value)
    assert "is not a valid run config" in message
    assert "n: Input should be greater than or equal to 1" in message
    assert "models[0].thnik: Extra inputs are not permitted" in message


def test_openai_model_needs_a_base_url() -> None:
    with pytest.raises(ValueError, match="needs a base_url"):
        ModelConfig(adapter="openai", tag="m")


# --- CLI -----------------------------------------------------------------------------------------------------------


def test_cli_run_prints_parse_outcomes(
    lab: Lab, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("bias_bench.runner.build_model", lab.make_model)
    config = tmp_path / "config.yaml"
    config.write_text(yaml.safe_dump(make_config().model_dump(exclude_none=True)), encoding="utf-8")
    args = ["run", "--config", str(config), "--tasks-dir", str(lab.tasks_dir), "--raw-dir", str(lab.raw_dir)]
    assert main([*args, "--cache-dir", str(tmp_path / "cache")]) == 0
    out = capsys.readouterr().out
    assert "fake-a" in out and "fake-b" in out and "invalid rate" in out
    assert len(json.loads((lab.raw_dir / "test.jsonl").read_text(encoding="utf-8").splitlines()[0])) > 10


def test_cli_run_reports_a_bad_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--config", str(tmp_path / "missing.yaml")]) == 1
    assert "cannot read the file" in capsys.readouterr().err
