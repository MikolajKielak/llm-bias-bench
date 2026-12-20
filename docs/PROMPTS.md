# Build plan: step-by-step prompts for Claude Code

Work through the milestones in order. Each one has:
- **Your part:** what you do by hand
- **Prompt:** what to paste into Claude Code
- **Done when:** what to check before moving on

Do each milestone on its own branch with its own pull request. Review **Files changed** on GitHub and merge. Then tell Claude Code: *"I merged the PR, switch to main and pull."*

Tip: keep Claude Code in a permission mode that asks before edits (press Shift+Tab to switch) while you learn the code.

---

## M1 · Repository, tooling, CI (1 evening)

**Your part:** unzip this kit into `Documents\llm-bias-bench`. In Command Prompt:
```bat
cd %USERPROFILE%\Documents\llm-bias-bench
git init
git add .
git commit -m "Project plan and task format"
gh repo create llm-bias-bench --public --source=. --remote=origin --push
claude
```

**Prompt:**
> Read CLAUDE.md and docs/SPEC.md. On a new branch, set up the Python project: pyproject.toml for a package called bias_bench (Python 3.13, pydantic, httpx, pyyaml, numpy, pandas, scipy; dev extras pytest and ruff), a `bias-bench` CLI entry point with a placeholder command, a smoke test, and a GitHub Actions workflow running ruff check, ruff format --check and pytest. Create the venv with `py -3.13 -m venv .venv`, install, run the tests, then open a PR. Explain each file you create.

**Done when:** the PR's CI check is green and you can explain what `pyproject.toml` does.

---

## M2 · Task schema + framing end-to-end with a fake model (1–2 evenings)

**Your part:** add one more isomorph of your own to `tasks/framing.yaml`.

**Prompt:**
> On a new branch, implement `bias_bench/tasks.py`: pydantic models for the task YAML format shown in tasks/framing.yaml, a loader that validates all files in tasks/, and prompt rendering with per-trial counterbalancing of option order and letters (seeded). Add `parse.py` for the `choice` answer type, and a `FakeModel` in `models.py` whose answers can be scripted. Write tests: schema validation errors are clear, counterbalancing is reproducible with a seed and balanced over many trials, parsing handles "B", "b)", "Answer: B" and refusals. Skip variants whose text still contains TODO, and warn about them. Don't change my task texts. Open a PR.

**Done when:** tests pass, and `bias-bench` can print a rendered framing prompt for each condition.

---

## M3 · Ollama, cache, runner, pilot (1 evening plus run time)

**Your part:** install Ollama (https://ollama.com), then pull two small models from different families. Use `ollama list` to see what's installed.
```bat
ollama pull llama3.2:3b
ollama pull qwen3:4b
```
Pick other models if these tags aren't available. Smaller models run faster on a laptop.

**Prompt:**
> On a new branch, add an Ollama adapter (and an OpenAI-compatible one sharing the same interface) to models.py. Record each model's exact tag and digest from the Ollama API. Add an on-disk cache in .cache/ and a resumable runner (`bias-bench run --config configs/pilot.yaml`) that writes one JSONL line per call to results/raw/<run_id>.jsonl with all fields listed in docs/SPEC.md section 6. Create configs/pilot.yaml: framing only, my two models, n=30, temperature 1.0, seed 1. Test everything with FakeModel only. Then run the pilot and show me the parse-failure rate per model. Open a PR.

**Done when:** `results/raw/` has a pilot file, and you've read 10 raw responses yourself.

---

## M4 · Metrics, bootstrap, first result (1–2 evenings) → first CV-worthy result

**Prompt:**
> On a new branch, implement stats.py (bootstrap CIs, 10,000 resamples, fixed seed; bootstrap differences directly), metrics.py with framing_effect, and report.py that turns results/raw into results/summary.json and a Markdown table comparing each model's framing effect (with 95% CI and invalid-answer rate) with the human baseline from baselines/human.yaml. Add a position-bias check: the share of answers choosing the first-listed option. Add a matplotlib figure in analysis/. Explain the bootstrap to me in plain words. Open a PR.

**Done when:** you can say "model X shows a framing effect of 0.31 [0.18, 0.44] vs 0.50 in humans" and explain what the interval means. The numbers here are only an illustration.

---

## M5 · The other five tasks (your main part: 2–3 evenings)

**Your part (no AI writing here):**
- For each of `conjunction`, `crt`, `anchoring`, `base_rate` and `wason`, create `tasks/<id>.yaml` in the framing format. Copy the canonical text from the original paper, and write **three isomorphs** yourself.
- Look up each human baseline in the original paper and fill in `baselines/human.yaml` with page or table, and your initials in `checked_by`.

**Prompt:**
> I added five task files and their baselines. Validate them: schema errors, isomorphs whose numbers or logic don't match the canonical structure, normative answers that look wrong (for base_rate, compute the Bayesian answer from my numbers and compare). Report problems and don't edit my texts. Then add the answer types and metrics these tasks need (numeric answers for crt, anchoring and base_rate; card selections for wason), with tests. Open a PR.

---

## M6 · Full run (an evening to set up, overnight to run)

**Prompt:**
> Create configs/full.yaml: all tasks and variants, my 3–5 models, n=100 at temperature 1.0 plus one temperature-0 run, seed 1. Estimate the number of calls and the runtime from the pilot first and tell me before starting. Run it so it can resume if interrupted, then generate the report.

---

## M7 · Contamination gap + recognition probe (RQ2)

**Prompt:**
> On a new branch, add the contamination analysis: for each model × task, the metric on canonical vs the pooled isomorphs, and their difference with a bootstrap CI. Add `bias-bench probe`, which asks each model whether it recognises each variant and what it is called, and report recognition rate per variant type. Add a figure and a short Markdown summary. Open a PR.

---

## M8 · Dashboard + GitHub Pages

**Prompt:**
> On a new branch, build a static dashboard in web/ (Next.js static export, TypeScript, Tailwind) that reads results/summary.json at build time. Pages: overview (models vs human baseline per task), contamination gap, and per-task detail with example prompts. Every chart needs a table alternative, keyboard access and good contrast. Add a GitHub Actions workflow that builds it and deploys to GitHub Pages. Tell me which repo settings I need to change. Open a PR.

**Done when:** the dashboard is live at `https://mikolajkielak.github.io/llm-bias-bench/`. Put that link on your CV.

---

## M9 · Write-up

**Your part:** write `docs/REPORT.md` yourself: introduction, related work (from your reading), method, results, limitations. Aim for 4–6 pages.

**Prompt (only after you've written a draft):**
> Review my draft docs/REPORT.md like a strict reviewer: unsupported claims, numbers that don't match results/summary.json, missing limitations, unclear method. List the problems and don't rewrite the text.

---

## M10 · Extensions (pick one or both)

- **Polish (RQ3):** you translate the canonical texts and isomorphs (`*-pl` variants). Then:
  > Add the EN vs PL comparison per model × task with bootstrap CIs, plus a figure and a dashboard section.
- **Thinking on vs off (RQ4):** for models with a thinking toggle in Ollama:
  > Add a `think` parameter to the Ollama adapter and config, record it in the raw data, rerun on one model with thinking on and off, and add the comparison to the report and dashboard.
