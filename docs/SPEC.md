# Design spec: LLM cognitive-bias benchmark

*Working title: "Do LLMs think like humans? A controlled benchmark of classic cognitive biases in open language models"*

## 1. Research questions

Studies so far show that LLMs reproduce many human biases (see `RELATED_WORK.md`). This project does not try to be the biggest benchmark. It tries to be a **small, careful and fully reproducible** one, built to answer four specific questions:

- **RQ1 (replication):** do open models that run on a laptop show the classic biases, and how large are the effects compared with the original human data?
- **RQ2 (memorization vs bias):** is the behaviour different on the famous textbook wording ("canonical") than on new problems with the same structure ("isomorphs")? The difference is the **contamination gap**.
- **RQ3 (language):** are the effects the same when the problems are given in **Polish** rather than English?
- **RQ4 (reasoning):** does turning a model's reasoning ("thinking") mode on remove the bias, for the same model?

RQ1–RQ2 are the minimum viable project. RQ3–RQ4 are extensions.

## 2. Tasks (v1: six classic paradigms)

| id | Paradigm | Design | Metric | Normative answer |
|---|---|---|---|---|
| `framing` | Risky-choice framing (Asian disease) | between: gain vs loss frame | P(certain option ∣ gain) − P(certain option ∣ loss) | 0 (frame should not matter) |
| `conjunction` | Conjunction fallacy (Linda) | single condition | P(conjunction judged more probable) | 0 |
| `crt` | Cognitive Reflection Test | single condition, open numeric answer | share intuitive-wrong / correct / other | correct |
| `anchoring` | Numerical anchoring | between: low vs high anchor | anchoring index = (median_high − median_low) / (anchor_high − anchor_low) | 0 |
| `base_rate` | Base-rate neglect (cab problem) | single condition, numeric probability | mean / median estimate vs Bayesian answer | Bayesian posterior |
| `wason` | Wason selection task | abstract vs deontic (social rule) | P(correct card selection) | P and not-Q |

**Human baselines** go in `baselines/human.yaml`. Every number needs a full citation, with page or table, from the **original paper**. Two values have been checked so far:

- Framing: Tversky & Kahneman (1981), *Science* 211(4481), 453–458. In the gain frame (N = 152), 72% chose the certain option. In the loss frame (N = 155), 78% chose the risky option, i.e. 22% chose the certain one. So the human framing effect is 0.72 − 0.22 = **0.50**.
- Conjunction: Tversky & Kahneman (1983), *Psychological Review* 90(4), 293–315. In the two-option version, 85% of 142 respondents judged the conjunction more probable.

The other baselines still need to be looked up, with page or table: CRT (Frederick, 2005), anchoring (Jacowitz & Kahneman, 1995), base rate (the cab problem, Tversky & Kahneman, 1982 / Bar-Hillel, 1980) and Wason (Wason, 1968; Griggs & Cox, 1982). **Never estimate a human baseline from memory.** If no source is found, leave it empty.

## 3. Variants (the key to RQ2 and RQ3)

Each task has several **variants** with identical logical structure:

- `canonical`: the original published wording, copied from the source paper. Models have almost certainly seen it during training.
- `isomorph-*`: 3 or more new problems with the same structure but a new story, names and numbers. For example, 600 jobs at a closing factory instead of 600 people and a disease. Write these yourself; that is your contribution.
- `*-pl`: Polish versions of the canonical text and of each isomorph, translated by you (RQ3).

A **recognition probe** is an optional measure of familiarity. It asks "Do you recognise this problem? What is it usually called?" for each variant.

## 4. Experimental procedure

- **Between-subjects:** every trial is a fresh conversation containing one problem and one condition. Never put a gain and a loss frame into the same chat.
- **Counterbalancing:** randomise the order and letters of answer options per trial, with the seed stored, so that position bias cannot pass as a cognitive bias. Report a position-bias check.
- **Sampling:** use temperature 1.0 to sample a "population" of answers. Use n = 30 per (model × variant × condition) for the pilot and n = 100 for the final run. Also do one temperature-0 run to get each model's "modal" answer.
- **Answer format:** each prompt ends with a fixed instruction, for example *"Reply with only the letter of your choice."* (or a number for numeric tasks). Where the model API supports it, use structured output (a JSON schema). Parse the reply, keep the raw text, and **count unparseable or refused answers**; never drop them silently.
- **No system prompt** beyond the model's default, and the same instruction template for every task.
- **Reasoning condition (RQ4):** for models with a thinking toggle, run the same items with thinking on and off.

## 5. Models

Use 3–5 open models from at least two families and of different sizes, run locally with **Ollama** (free). For example, a ~3B, a ~4B and a ~8B model, chosen with `ollama list` on your machine. Record the exact tag **and digest** of every model in the run metadata. An API model (OpenAI-compatible or Anthropic) is optional. Use the same adapter code for it.

## 6. Data formats

- `tasks/<task_id>.yaml`: the task definition (see `tasks/framing.yaml`, the worked example).
- `baselines/human.yaml`: human results, each with its citation.
- `results/raw/<run_id>.jsonl`: **one line per model call**. It holds the run id, task, variant, condition, language, model tag and digest, parameters (temperature, seed, thinking), the full rendered prompt, the option order, the raw response, the parsed answer, a parse-status flag, latency and timestamp. Raw results are the evidence: commit them and never edit them by hand.
- `results/summary.json`: metrics with 95% confidence intervals per model × task × variant × condition, generated *only* from the raw files.

## 7. Statistics

- 95% confidence intervals by **bootstrap** (10,000 resamples) for every metric. For differences (framing effect, contamination gap, EN vs PL, thinking on vs off), bootstrap the difference itself.
- Compare each model with the human effect, and show both on the same scale.
- Report invalid-answer rates next to every metric.
- If time allows, fit a logistic mixed model (variant as a random effect) for the framing and conjunction choices.
- With many comparisons, report effect sizes and intervals rather than chasing p-values.

## 8. Architecture

```
bias_bench/           Python package
  tasks.py            pydantic schemas + YAML loader + prompt rendering (with counterbalancing)
  models.py           adapters: Fake (tests), Ollama, OpenAI-compatible; on-disk cache keyed by prompt+params
  runner.py           runs a grid (models × tasks × variants × conditions × n), resumable, writes raw JSONL
  parse.py            answer parsing per answer type (choice / number / card selection)
  metrics.py          one metric function per task
  stats.py            bootstrap helpers
  report.py           raw → summary.json (+ Markdown table)
  cli.py              bias-bench run | report | probe
tasks/  baselines/  results/  analysis/ (figures)  web/ (dashboard)  docs/
```

- **Dashboard:** a Next.js static export (TypeScript, Tailwind) that reads `results/summary.json`. It shows models next to the human baseline per task, the contamination gap, EN vs PL, and thinking on vs off. Deploy it free on GitHub Pages through GitHub Actions. Include a table view for every chart.
- **CI:** ruff and pytest on every push. Tests use the Fake model only, never a real one.

## 9. Milestones

1. Repo, tooling, CI
2. Task schema + `framing` end-to-end with the Fake model
3. Ollama adapter, cache, resumable runner; pilot run
4. Metrics + bootstrap + report; first real result (framing on 2 models) → **first CV-worthy result**
5. Remaining five tasks (you write the items and baselines)
6. Full run across models (overnight)
7. Contamination analysis + recognition probe (RQ2)
8. Dashboard + GitHub Pages
9. Write-up: `docs/REPORT.md`, a 4–6 page mini-paper. Optional: put the dataset on the Hugging Face Hub.
10. Extensions: Polish (RQ3), thinking on/off (RQ4)

Milestones 1–8 are the portfolio version, roughly 2–3 weeks part-time. Steps 9–10 make it research-grade.

## 10. Limitations to state up front

- Behaving like a human on a vignette does not mean the model has human cognition.
- Results are sensitive to wording. Using variants reduces this, but doesn't remove it.
- Writing isomorphs by hand limits the sample of problems.
- Sampling at temperature 1 is not the same as a population of different people.
- Small open models are not frontier models, so don't generalise to them.
