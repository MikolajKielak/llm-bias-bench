# Progress

Notes on the state of the study, open questions and decisions still to make.

## Status (2026-12-22)

- pilot-v4 finished: all 6 tasks, qwen3:8b (think off) and llama3.1:8b, temperature 1.0, n = 32, max_tokens 1024,
  2,624 calls. Run on Windows 10, GTX 1060 6 GB (models ~25% CPU / 75% GPU), Ollama at localhost.
  Raw data `results/raw/pilot-v4.jsonl`, report `results/pilot-v4/summary.md`, branch `pilot-v4`.
- Next: review the pilot-v4 report (answer classes, metrics with n, invalid replies, anchoring diagnostics,
  the canonical estimates ≥ 90 check below), then decide item revisions and the canonical anchoring wording.
- Then M6 (full run). The project may move to a Linux PC with an RX 9070 XT (16 GB): run the whole full run on one
  machine and record its hardware and Ollama version. Check that `ollama ps` shows 100% GPU and that the model digests
  match before running.

## Open questions

- Exploratory question for the analysis plan: does the framing effect depend on option order (llama pilot-v3 hint, n≈30 per cell)?

## Pre-specified checks

- Anchoring, canonical wording (decided 2026-12-22, before pilot-v4): the canonical keeps the paper's phrase "the
  percentage of African countries in the United Nations". If more than 10% of canonical estimates in either condition
  are 90 or above in pilot-v4, the canonical quantity is switched to "the percentage of the member states of the
  United Nations that are African countries" before the freeze. Otherwise it stays. The report shows this share
  ("estimates ≥ 90", per variant and condition, over valid estimates).
