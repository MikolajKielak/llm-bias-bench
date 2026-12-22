# Progress

Notes on the state of the study, open questions and decisions still to make.

## Status (2026-12-22)

- pilot-v4 is done and merged (PR #17): all 6 tasks, qwen3:8b (think off) and llama3.1:8b, temperature 1.0, n = 32,
  max_tokens 1024, 2,624 calls. Run on Windows 10, GTX 1060 6 GB (models ~25% CPU / 75% GPU).
  Raw data `results/raw/pilot-v4.jsonl`, report `results/pilot-v4/summary.md`.
- Parser version 3 (decided after the pilot-v4 report): a bare number may end in one full stop ("53." is 53);
  "53%.", "5 cents." and "$0.05." stay unparseable. All summaries are regenerated with it; 19 llama3.1:8b replies
  changed from unparseable to direct (13 anchoring estimates in pilot-v4, 3 CRT answers each in pilot-v3 and pilot-v4).
- The pre-specified anchoring check (below) gave 0% canonical estimates ≥ 90 in both conditions for both models,
  so the canonical wording stays.
- Items kept unchanged after pilot-v3, as decided: conjunction isomorph-marta (llama P(conjunction) 0.06 again in
  pilot-v4) and CRT canonical-bat (qwen never gives the correct answer). Items are revised only for measurement
  problems.

## Next

1. Decide the open items below.
2. M6, the full run: choose 3–5 models, write `configs/full.yaml`, estimate calls and runtime from pilot-v4 before
   starting. pilot-v4 took about 1.4 h of model time for qwen3:8b and 2.1 h for llama3.1:8b on the GTX 1060.
3. The project may move to a Linux PC with an RX 9070 XT (16 GB). Run the whole full run on one machine and record
   its hardware and Ollama version. Before running, check that `ollama ps` shows 100% GPU and that model digests match
   (qwen3:8b `500a1f067a9f…`, llama3.1:8b `46e0c10c039e…`). With 16 GB, models larger than the earlier ≤ 5 GB limit
   fit fully on the GPU.

## Open questions

- Exploratory question for the analysis plan: does the framing effect depend on option order (llama pilot-v3 hint, n≈30 per cell)?
- Base rate, pilot-v4: llama3.1:8b gives no direct answers (77% reasoned, 23% invalid; 16 of the invalid replies hit
  max_tokens 1024), so its primary metrics have n = 0; qwen3:8b has none on isomorph-suitcase and isomorph-warblers.
  Options: raise max_tokens for the full run, or use direct + reasoned answers as the primary view for this task.
- CRT isomorph-bat, pilot-v4: qwen3:8b gives no direct answers (its replies end in a sentence such as "The paddle
  costs 15."). Measurement problem or result?
- Anchoring isomorph-2, pilot-v4: llama3.1:8b shows reverse anchoring, index −0.23 [−0.37, −0.03] (one variant, a
  pilot). qwen3:8b shows no anchoring on the canonical item (median 55 in both conditions; true value 28).
- Wason canonical-deontic, pilot-v4: 6 llama3.1:8b replies are numbers such as "21, 16, 22" instead of card labels
  (invalid as the rules stand).

## Pre-specified checks

- Anchoring, canonical wording (decided 2026-12-22, before pilot-v4): the canonical keeps the paper's phrase "the
  percentage of African countries in the United Nations". If more than 10% of canonical estimates in either condition
  are 90 or above in pilot-v4, the canonical quantity is switched to "the percentage of the member states of the
  United Nations that are African countries" before the freeze. Otherwise it stays. The report shows this share
  ("estimates ≥ 90", per variant and condition, over valid estimates).
