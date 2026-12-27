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

**Tools:** 
Claude Code for writing and checking some parts of the code that I had problem with.

**What AI did**
- Used for checks and some code improvements
- Proposed the study design and laid out the options for each
  methodological decision.


**What I did**
- Made the design decisions, choosing between the alternatives at each step:
  the counterbalancing scheme, the scoring and parsing rules, how to treat
  answers given after visible reasoning, and strict pooling.
- Found the original papers, and the canonical items and human baselines
  are taken from them and cited by page.
- Reviewed and merged every pull request.
- Ran four pilot studies on my own hardware and decided how to respond to
  what they showed, including the rule that items are revised only for
  measurement problems, never because a model did or did not show a bias.
  Proposed the study design and laid out the options for each
  methodological decision.
- Drafted the isomorph variants of each task. 
- Transcribed the canonical problems from the original papers I provided.
