# Do LLMs think like humans?

**A small, controlled and fully reproducible benchmark of classic cognitive biases in open language models.**

> 🚧 Work in progress: see [`docs/PROMPTS.md`](docs/PROMPTS.md) for the build plan.

Do language models fall for the same reasoning traps as people, or do they only recognise the famous textbook problems? This project gives six classic paradigms from cognitive psychology to open models running locally, and compares them with the original human data:

- framing
- the conjunction fallacy
- the Cognitive Reflection Test
- anchoring
- base-rate neglect
- the Wason selection task

## Research questions

1. **Replication:** do small open models show the classic biases, and how large are the effects compared with humans?
2. **Memorization vs bias:** does behaviour change between the canonical textbook wording and new problems with the same logical structure (the *contamination gap*)?
3. **Language:** do the effects hold in Polish?
4. **Reasoning:** does turning a model's reasoning mode on remove the bias?

## Method in brief

- Between-subjects trials (one fresh conversation per problem and condition), with option order counterbalanced.
- Repeated sampling per item, with bootstrap 95% confidence intervals.
- Every raw model response is logged with its model digest and parameters, and the results are regenerated from those logs.
- Human baselines are taken from the original studies, with citations (`baselines/human.yaml`).

Details: [`docs/SPEC.md`](docs/SPEC.md) · related work: [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md)

## Results

**Dashboard:** <https://mikolajkielak.github.io/llm-bias-bench/> (published from `main` by GitHub Actions)

Four models, 100 trials per problem and condition. Full tables with confidence intervals:
[`results/full/summary.md`](results/full/summary.md) and, for famous vs new problems,
[`results/full/contamination.md`](results/full/contamination.md). Checks decided after seeing the results:
[`results/full/sensitivity.md`](results/full/sensitivity.md).

To build the dashboard locally (Node 26): `cd web`, `npm ci`, `npm run dev`, then open
<http://localhost:3000/llm-bias-bench/>. It reads `results/full/` and `results/raw/full.jsonl` at build time.

## How I used AI

*Write this yourself at the end. Say what you did and what the coding assistant did, how you checked its work, and one thing it got wrong.*
