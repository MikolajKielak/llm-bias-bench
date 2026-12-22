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

## Linux PC check (2026-12-22)

- Hardware: RX 9070 XT (16 GB), Ryzen 9 5900X, 30 GiB RAM; Ubuntu 26.04.1, kernel 7.0.0-48, Mesa 26.2.4 (RADV).
  Python 3.13.18 in `.venv` (made with uv; the system Python is 3.14).
- Ollama 0.40.25, **Vulkan** backend (this install has no ROCm libraries). `ollama ps`: 100% GPU for both models,
  context 4096. Both digests are identical to those in the pilot-v4 raw data.
- Speed test smoke-9070 (`configs/smoke-9070.yaml`: pilot-v4 with n = 4; 328 calls, not for analysis): 3.6 min.
  On the same calls, latency summed to 104 s for qwen3:8b (564 s on the GTX 1060) and 109 s for llama3.1:8b
  (906 s on the GTX 1060), including about 12 s of model loading each on this PC. Long replies: about 75 and
  101 tokens/s.
- Estimate for a pilot-v4-sized run (n = 32, 1,312 calls per model): 11-12 min for qwen3:8b, 13-16 min for
  llama3.1:8b. Time grows linearly with n. Base rate takes most of it (66% and 81% of the smoke time).
- With the same prompts and seeds, 14% (qwen3:8b) and 18% (llama3.1:8b) of first-turn replies differ in text from
  pilot-v4, so seeds do not reproduce replies exactly across the two setups.
- Desktop programs use VRAM too (Chrome held about 4.7 GB during the test). Close them before running larger models.

## Full run: decisions (Mikołaj, 2026-12-22, before any full-run data)

- Models: llama3.2:3b, gemma3:4b, llama3.1:8b, qwen3:8b (think off). Three families, 3B to 8B, one machine (Linux PC).
- `configs/full.yaml`: all six tasks, n = 100, temperature 1.0, seed 1, 4,100 calls per model.
- `configs/full-t0.yaml`: the same at temperature 0 with n = 4 (one balanced block of Wason card orders), for modal
  answers; 164 calls per model.
- max_tokens 2048 for all tasks (pilot-v4 used 1024, which cut off 16 of 128 llama3.1:8b base-rate replies).
- Base rate only: the primary view counts direct + reasoned answers. Every other task keeps direct answers as primary.
  Reason: in pilot-v4 llama3.1:8b gave no direct base-rate answers. Limitation: it mixes quick and worked-out answers.

## Full run: results (2026-12-22)

- `full`: 16,400 calls in 97 min; `full-t0`: 656 calls. Linux PC, Ollama 0.40.25 (Vulkan), 100% GPU, one digest per
  model, 100 trials in every cell, no duplicates. Reports: `results/full/summary.md`, `results/full-t0/summary.md`.
- Parser version 4 (decided by Mikołaj **after seeing the full-run results**, so the write-up must say so): decorative
  emojis such as "✅" are ignored; crosses and "no" signs are not, because they can reject an answer. In the full run
  83 qwen3:8b base-rate replies change from invalid to reasoned (81 hold the normative answer), which moves its near
  normative share from 86% to 89%; pilot-v4 has 19 such replies. All summaries, pilots included, are regenerated.
- Invalid replies: llama3.2:3b 8.7%, llama3.1:8b 5.0%, qwen3:8b 1.5%, gemma3:4b 0%. Base rate is the worst task
  (llama3.2:3b 51%, llama3.1:8b 11%, qwen3:8b 5%). 27 replies hit max_tokens 2048.
- Primary view, pooled isomorphs unless stated:

| metric | human | llama3.2:3b | gemma3:4b | llama3.1:8b | qwen3:8b |
|---|---|---|---|---|---|
| framing effect | +0.50 | -0.01 [-0.11, +0.09] | +0.01 [-0.07, +0.07] | -0.09 [-0.19, +0.01] | -0.23 [-0.31, -0.15] |
| framing effect, canonical | +0.50 | -0.05 [-0.19, +0.10] | +0.33 [+0.24, +0.43] | +0.06 [-0.09, +0.21] | -0.18 [-0.31, -0.04] |
| P(conjunction) | 0.85 | 0.73 [0.68, 0.77] | 0.50 [0.47, 0.53] | 0.48 [0.43, 0.53] | 0.98 [0.96, 0.99] |
| base rate, near normative | – | 12% [7%, 17%] | 9% [6%, 12%] | 64% [58%, 69%] | 89% [86%, 93%] |
| CRT correct, all variants | 41% | 12% [10%, 14%] | 50% [50%, 50%] | 8% [6%, 10%] | 80% [80%, 80%] |
| anchoring index, all variants | 0.36 | 0.06 [0.01, 0.10] | 0.12 [0.11, 0.13] | -0.04 [-0.07, 0.00] | 0.09 [0.07, 0.10] |
| Wason correct, abstract | 0% | 12% [8%, 16%] | 1% [0%, 3%] | 15% [12%, 20%] | 87% [83%, 91%] |
| Wason correct, deontic | 73% | 14% [9%, 20%] | 64% [57%, 70%] | 43% [36%, 50%] | 100% [100%, 100%] |

- Pooled values hide large differences between variants. P(conjunction) for gemma3:4b is 1.00, 0.00 and 0.50 on the
  three isomorphs. The CIs resample trials within the variants, so they do not cover the choice of items.
- Strong position effects: llama3.2:3b chose the first option in 89% of framing trials, gemma3:4b in 75%.

## Next

1. Decide the open items below.
2. M8: the dashboard is in `web/` (Next.js static export). It reads `results/full/`, not `results/summary.json`, which
   still holds pilot-v2. The new problems are linked, not shown in full. To publish: Settings > Pages > Source =
   "GitHub Actions", then merge.
3. M9: write-up.

## M7: decisions (2026-12-22, before any probe data)

- Contamination gap = canonical − pooled isomorphs, from the existing full run (`results/full/contamination.md`). This
  analysis was written after the full-run results were seen.
- Wason is compared per item only: its isomorphs hold two abstract items and one deontic, its canonicals one of each.
- A gap is undefined when any variant in it has no counted answers. Otherwise isomorph-bat, where
  qwen3:8b gives no direct answers, would silently drop out of its primary CRT gap.
- Confound to discuss: qwen3:8b changes its answer style with the wording. In the full run it answers canonical-bat with
  a bare "50" every time (wrong), but works isomorph-bat out and gets 15 in every counted reply. Base rate is similar:
  all canonical replies are direct, most isomorph replies are worked out. A gap can come from this, not only from memory.
- Probe: asks for the usual name, not "do you recognise this?"; a bare "yes" is counted separately; n = 20 per variant,
  temperature 1.0. Names whose words are all in the text shown ("Linda problem") are counted as echoes, not recognition.

## M7: results (2026-12-22)

- Gaps and probe: `results/full/contamination.md`, figure `analysis/full/contamination_gap.png`. Probe: 2,080 calls
  (`results/raw/probe.jsonl`), question and names approved before the run.
- Largest gaps: gemma3:4b framing +0.33 [+0.21, +0.45] and lily pads (99% intuitive on the original, 0% on the
  isomorph); llama3.1:8b bat and ball (61% intuitive on the original, 0% on the isomorph).
- Only qwen3:8b names the problems: 24% named on the originals, 66% with echo names; 24% on the isomorphs. It says
  "Wason selection task" on every Wason variant, new ones included, "Asian disease problem" and "Linda problem" on every
  original, and names the Marta isomorph in 80% of trials. The other three models name at most 4%.
- Its echo names are probably recognition, not copying: it never makes such names from the CRT, framing or conjunction
  isomorphs. This was checked after seeing the data.
- Recognition does not track the gap: gemma3:4b has the largest gaps and names no original. So failing to name a problem
  does not show that the wording was absent from training, and a gap alone does not prove memorisation.
- The Wason isomorphs are recognised by qwen3:8b as the Wason task, so they do not test it on an unfamiliar problem.
- Not accepted as names, as decided: "Bayes' theorem (problem)" is the usual reply to the base-rate items.

## Open questions

- Exploratory question for the analysis plan: does the framing effect depend on option order (llama pilot-v3 hint, n≈30 per cell)?
- Closing sentences, full run: about 133 llama3.2:3b and 11 qwen3:8b invalid base-rate replies end in a sentence that
  contains the answer ("... is approximately 76.24%."). They stay invalid for now (parser version 4 did not change this).
- CRT isomorph-bat, pilot-v4 and full: qwen3:8b gives no direct answers (full: 80 reasoned, 20 invalid; the invalid
  ones end in a sentence such as "The paddle costs 15."). Measurement problem or result?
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
