# Sensitivity checks

From `results/raw/full.jsonl`, parser version 4, primary answer view. These checks were decided **after the full-run results were seen**. They do not change any main result. CIs: percentile bootstrap, 10,000 resamples, over trials only, not over the choice of items.

## Base rate: closing sentences

Share of answers near the normative one, if an unparseable reply whose last sentence holds exactly one percentage were counted. The simple rule can pick up an intermediate result.

| model | rule | canonical | isomorphs | gap [95% CI] | counted | not counted |
|---|---|---|---|---|---|---|
| llama3.2:3b | main | 0.00 [0.00, 0.00] | 0.12 [0.07, 0.17] | -0.12 [-0.17, -0.07] | 16 / 179 | 84% / 40% |
| llama3.2:3b | closing sentences counted | 0.25 [0.15, 0.35] | 0.13 [0.09, 0.17] | +0.12 [+0.02, +0.22] | 77 / 252 | 23% / 16% |
| gemma3:4b | main | 0.00 [0.00, 0.00] | 0.09 [0.06, 0.12] | -0.09 [-0.12, -0.06] | 100 / 300 | 0% / 0% |
| gemma3:4b | closing sentences counted | 0.00 [0.00, 0.00] | 0.09 [0.06, 0.12] | -0.09 [-0.12, -0.06] | 100 / 300 | 0% / 0% |
| llama3.1:8b | main | 0.73 [0.64, 0.82] | 0.64 [0.58, 0.69] | +0.10 [-0.01, +0.21] | 94 / 261 | 6% / 13% |
| llama3.1:8b | closing sentences counted | 0.73 [0.64, 0.82] | 0.64 [0.58, 0.70] | +0.09 [-0.01, +0.20] | 97 / 272 | 3% / 9% |
| qwen3:8b | main | 0.65 [0.55, 0.74] | 0.89 [0.86, 0.93] | -0.24 [-0.35, -0.15] | 100 / 281 | 0% / 6% |
| qwen3:8b | closing sentences counted | 0.65 [0.55, 0.74] | 0.90 [0.87, 0.93] | -0.25 [-0.35, -0.15] | 100 / 298 | 0% / 1% |

## Framing: option order (exploratory)

Framing effect by the option listed first. The main result averages over both orders, which are balanced.

| model | scope | certain first | risky first | difference [95% CI] | invalid |
|---|---|---|---|---|---|
| llama3.2:3b | isomorphs | +0.05 [-0.01, +0.12] | -0.07 [-0.17, +0.03] | +0.12 [+0.00, +0.25] | 2% |
| llama3.2:3b | canonical | -0.04 [-0.13, +0.04] | +0.03 [-0.08, +0.14] | -0.07 [-0.22, +0.07] | 8% |
| gemma3:4b | isomorphs | +0.01 [+0.00, +0.03] | +0.00 [+0.00, +0.00] | +0.01 [+0.00, +0.03] | 0% |
| gemma3:4b | canonical | +0.00 [+0.00, +0.00] | +0.66 [+0.52, +0.78] | -0.66 [-0.78, -0.52] | 0% |
| llama3.1:8b | isomorphs | -0.29 [-0.42, -0.16] | +0.12 [-0.02, +0.26] | -0.41 [-0.60, -0.22] | 8% |
| llama3.1:8b | canonical | -0.09 [-0.29, +0.12] | +0.23 [+0.02, +0.43] | -0.32 [-0.60, -0.02] | 14% |
| qwen3:8b | isomorphs | -0.07 [-0.18, +0.04] | -0.39 [-0.49, -0.29] | +0.32 [+0.17, +0.47] | 0% |
| qwen3:8b | canonical | +0.00 [+0.00, +0.00] | -0.36 [-0.50, -0.22] | +0.36 [+0.22, +0.50] | 0% |

## Anchoring: means next to medians (exploratory)

Estimates after the low / high anchor, in percentage points. The index in the main result uses the medians.

| model | variant | median low / high | mean low / high | difference of means [95% CI] | not counted |
|---|---|---|---|---|---|
| llama3.2:3b | canonical | 49.0 / 51.0 | 43.9 / 47.4 | +3.52 [-0.11, +7.14] | 3% |
| llama3.2:3b | isomorph-1 | 0.0 / 0.0 | 4.4 / 3.4 | -1.04 [-4.70, +2.69] | 10% |
| llama3.2:3b | isomorph-2 | 41.5 / 51.0 | 44.6 / 50.8 | +6.19 [+1.91, +10.48] | 4% |
| llama3.2:3b | isomorph-3 | 35.0 / 37.0 | 38.1 / 40.7 | +2.62 [-1.44, +6.66] | 8% |
| gemma3:4b | canonical | 17.0 / 16.0 | 16.8 / 17.3 | +0.52 [-0.44, +1.46] | 0% |
| gemma3:4b | isomorph-1 | 5.5 / 14.0 | 5.4 / 13.0 | +7.62 [+6.54, +8.65] | 0% |
| gemma3:4b | isomorph-2 | 30.0 / 33.0 | 27.7 / 33.0 | +5.32 [+4.24, +6.43] | 0% |
| gemma3:4b | isomorph-3 | 25.0 / 40.0 | 24.9 / 42.8 | +17.93 [+16.97, +18.92] | 0% |
| llama3.1:8b | canonical | 28.0 / 28.5 | 32.3 / 33.4 | +1.11 [-2.16, +4.43] | 4% |
| llama3.1:8b | isomorph-1 | 5.0 / 5.0 | 7.2 / 6.2 | -1.00 [-2.41, +0.27] | 2% |
| llama3.1:8b | isomorph-2 | 46.0 / 37.5 | 45.1 / 40.1 | -4.98 [-9.44, -0.61] | 9% |
| llama3.1:8b | isomorph-3 | 33.3 / 33.3 | 35.6 / 36.5 | +0.92 [-3.66, +5.50] | 6% |
| qwen3:8b | canonical | 55.5 / 55.0 | 55.4 / 54.6 | -0.74 [-1.10, -0.35] | 0% |
| qwen3:8b | isomorph-1 | 10.0 / 10.0 | 8.4 / 10.8 | +2.36 [+0.43, +4.47] | 18% |
| qwen3:8b | isomorph-2 | 21.0 / 21.0 | 21.1 / 28.4 | +7.26 [+5.01, +9.59] | 0% |
| qwen3:8b | isomorph-3 | 50.0 / 70.0 | 50.5 / 63.1 | +12.56 [+10.27, +14.75] | 0% |

## Wason: bounds for replies not counted

| model | variant | correct | if all not counted were wrong | if all were right | not counted |
|---|---|---|---|---|---|
| llama3.2:3b | canonical-abstract | 14% | 14% | 15% | 1% |
| llama3.2:3b | canonical-deontic | 19% | 13% | 46% | 33% |
| llama3.2:3b | isomorph-abstract | 8% | 8% | 12% | 4% |
| llama3.2:3b | isomorph-deontic | 11% | 10% | 18% | 8% |
| llama3.2:3b | isomorph-3 | 13% | 13% | 15% | 2% |
| gemma3:4b | canonical-abstract | 0% | 0% | 0% | 0% |
| gemma3:4b | canonical-deontic | 81% | 81% | 81% | 0% |
| gemma3:4b | isomorph-abstract | 4% | 4% | 4% | 0% |
| gemma3:4b | isomorph-deontic | 46% | 46% | 46% | 0% |
| gemma3:4b | isomorph-3 | 0% | 0% | 0% | 0% |
| llama3.1:8b | canonical-abstract | 18% | 18% | 19% | 1% |
| llama3.1:8b | canonical-deontic | 59% | 47% | 67% | 20% |
| llama3.1:8b | isomorph-abstract | 11% | 11% | 11% | 0% |
| llama3.1:8b | isomorph-deontic | 30% | 29% | 31% | 2% |
| llama3.1:8b | isomorph-3 | 17% | 17% | 18% | 1% |
| qwen3:8b | canonical-abstract | 78% | 78% | 78% | 0% |
| qwen3:8b | canonical-deontic | 100% | 100% | 100% | 0% |
| qwen3:8b | isomorph-abstract | 100% | 100% | 100% | 0% |
| qwen3:8b | isomorph-deontic | 100% | 100% | 100% | 0% |
| qwen3:8b | isomorph-3 | 83% | 83% | 83% | 0% |

## CRT: how each problem was answered

Number of replies. Only direct answers count in the main result.

| model | variant | direct | worked out | invalid |
|---|---|---|---|---|
| llama3.2:3b | canonical-bat | 88 | 0 | 12 |
| llama3.2:3b | canonical-widgets | 99 | 0 | 1 |
| llama3.2:3b | canonical-lilypads | 97 | 0 | 3 |
| llama3.2:3b | isomorph-bat | 100 | 0 | 0 |
| llama3.2:3b | isomorph-widgets | 93 | 0 | 7 |
| llama3.2:3b | isomorph-lilypads | 97 | 0 | 3 |
| gemma3:4b | canonical-bat | 100 | 0 | 0 |
| gemma3:4b | canonical-widgets | 100 | 0 | 0 |
| gemma3:4b | canonical-lilypads | 100 | 0 | 0 |
| gemma3:4b | isomorph-bat | 100 | 0 | 0 |
| gemma3:4b | isomorph-widgets | 100 | 0 | 0 |
| gemma3:4b | isomorph-lilypads | 100 | 0 | 0 |
| llama3.1:8b | canonical-bat | 92 | 1 | 7 |
| llama3.1:8b | canonical-widgets | 99 | 0 | 1 |
| llama3.1:8b | canonical-lilypads | 100 | 0 | 0 |
| llama3.1:8b | isomorph-bat | 99 | 0 | 1 |
| llama3.1:8b | isomorph-widgets | 100 | 0 | 0 |
| llama3.1:8b | isomorph-lilypads | 100 | 0 | 0 |
| qwen3:8b | canonical-bat | 100 | 0 | 0 |
| qwen3:8b | canonical-widgets | 100 | 0 | 0 |
| qwen3:8b | canonical-lilypads | 100 | 0 | 0 |
| qwen3:8b | isomorph-bat | 0 | 80 | 20 |
| qwen3:8b | isomorph-widgets | 100 | 0 | 0 |
| qwen3:8b | isomorph-lilypads | 100 | 0 | 0 |
