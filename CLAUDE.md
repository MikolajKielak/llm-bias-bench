# CLAUDE.md

Guidance for Claude Code working in this repository.

## What this is

A small, careful benchmark of classic cognitive biases (framing, conjunction fallacy, CRT, anchoring,
base-rate neglect, Wason) in open LLMs run locally with Ollama. The research questions are in `docs/SPEC.md`,
and the reading list in `docs/RELATED_WORK.md`. The project notes and decisions (`docs/PROGRESS.md`) and the build plan
(`docs/PROMPTS.md`) were removed when the project was finished; both are in the Git history at commit `e0a432a`.

The owner, Mikołaj, is a Cognitive Science & AI student building this as a portfolio and research project.
**He must understand and be able to defend every design decision**, so:

- Prefer small, reviewable changes. Explain non-obvious choices in 1–2 sentences.
- Work on a branch per milestone and open a pull request. Never commit straight to `main`.
- Ask before choosing between methodological options. Don't decide them silently.

## Division of work (important)

- **Mikołaj writes the science:** task items in `tasks/*.yaml` (canonical texts copied from sources, novel
  isomorphs, Polish translations) and human baselines in `baselines/human.yaml`.
  **Do not write, rewrite or "improve" task items or baseline numbers.** You may validate them and point out
  problems (schema errors, numbers that don't match the stated structure, a missing citation), but report the
  problem and leave the fix to him.
- **Claude writes the engineering:** the Python package, tests, CLI, statistics, report and dashboard code.

## Methodological invariants

- **Between-subjects:** each trial is one fresh conversation with one problem and one condition.
- **Counterbalance option order and letters** per trial, with a stored seed. Keep a position-bias check in the report.
- **Never drop unparseable or refused answers silently.** Count them and report the rate next to every metric.
- `results/raw/*.jsonl` is append-only evidence: one line per call, with the full prompt, the raw response,
  model tag **and digest**, parameters and seed. Never edit or delete it. Everything in `results/summary.json`
  is generated from it.
- Confidence intervals: bootstrap (10,000 resamples, fixed seed). For a difference, bootstrap the difference itself.
- Same instruction template for all tasks, and no system prompt beyond the model default.
- Never invent a human baseline value or citation. A missing value stays `null`.

## Engineering conventions

- Python 3.13 (create the venv with `py -3.13 -m venv .venv` on Windows). Packaging via `pyproject.toml`,
  pydantic for schemas, httpx for HTTP, pandas/numpy/scipy for stats, pytest, ruff (line length 120).
- Model adapters share one interface. `FakeModel` gives deterministic, scriptable answers for tests.
  **Tests never call a real model or the network.**
- Cache model calls on disk (`.cache/`, gitignored), keyed by a hash of prompt + model digest + params + seed,
  so interrupted runs resume.
- Windows: the owner uses Command Prompt or PowerShell. Make CLI output UTF-8-safe (reconfigure stdout) and
  use `pathlib` everywhere.
- CI (GitHub Actions): ruff check, ruff format --check, pytest; later, the dashboard build.

## Commands (fill in as they are created)

```bat
.venv\Scripts\activate
pytest -q
bias-bench validate
bias-bench render framing
bias-bench run --config configs\pilot-v2.yaml
bias-bench report --run pilot-v2
bias-bench sensitivity --run full
```
