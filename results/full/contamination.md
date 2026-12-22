# Contamination analysis

## Contamination gap

From `results/raw/full.jsonl`, parser version 4. Gap = canonical − isomorphs. Bold: the 95% CI excludes 0.

- A positive gap means more of the metric on the famous wording: more bias for framing, conjunction, CRT intuitive and anchoring; better answers for base rate, CRT correct and Wason.
- CIs: percentile bootstrap of the difference itself, 10,000 resamples within each variant x condition cell. They cover trial sampling only, **not the choice of items**. If the canonical value lies inside the range of the individual isomorphs, the gap is no larger than ordinary differences between items.
- Each: the individual isomorphs. Outside range: is the canonical value outside theirs (needs two or more)?
- Not counted: the share of replies left out, canonical / isomorphs. A gap is n/a when any variant in it has no counted answers, because dropping that variant would leave different items on the two sides.
- With this many comparisons some intervals exclude 0 by chance: read sizes, not only bold type.
- Wason has no row over all items, because its isomorphs contain more abstract items than its canonicals.

### Primary answer view

| metric | scope | model | canonical | isomorphs | gap [95% CI] | each | outside range | not counted |
|---|---|---|---|---|---|---|---|---|
| Framing effect | all | llama3.2:3b | -0.05 [-0.19, 0.10] | -0.01 [-0.10, 0.09] | -0.04 [-0.21, +0.14] | 0.01, -0.03 | yes | 8% / 2% |
| Framing effect | all | gemma3:4b | 0.33 [0.24, 0.43] | 0.01 [-0.07, 0.07] | **+0.33 [+0.21, +0.45]** | 0.01, 0.00 | yes | 0% / 0% |
| Framing effect | all | llama3.1:8b | 0.06 [-0.09, 0.21] | -0.09 [-0.19, 0.01] | +0.15 [-0.03, +0.33] | -0.06, -0.12 | yes | 14% / 8% |
| Framing effect | all | qwen3:8b | -0.18 [-0.31, -0.04] | -0.23 [-0.31, -0.15] | +0.05 [-0.10, +0.20] | -0.09, -0.37 | no | 0% / 0% |
| P(conjunction) | all | llama3.2:3b | 0.67 [0.58, 0.76] | 0.73 [0.68, 0.77] | -0.06 [-0.16, +0.05] | 0.87, 0.45, 0.85 | no | 0% / 1% |
| P(conjunction) | all | gemma3:4b | 1.00 [1.00, 1.00] | 0.50 [0.47, 0.53] | **+0.50 [+0.47, +0.53]** | 0.50, 0.00, 1.00 | no | 0% / 0% |
| P(conjunction) | all | llama3.1:8b | 0.74 [0.65, 0.83] | 0.48 [0.44, 0.53] | **+0.26 [+0.15, +0.36]** | 0.80, 0.12, 0.54 | no | 10% / 5% |
| P(conjunction) | all | qwen3:8b | 1.00 [1.00, 1.00] | 0.98 [0.96, 0.99] | **+0.02 [+0.01, +0.04]** | 1.00, 0.94, 1.00 | no | 0% / 0% |
| Base rate, near normative | all | llama3.2:3b | 0.00 [0.00, 0.00] | 0.12 [0.07, 0.17] | **-0.12 [-0.17, -0.07]** | 0.12, 0.16, 0.08 | yes | 84% / 40% |
| Base rate, near normative | all | gemma3:4b | 0.00 [0.00, 0.00] | 0.09 [0.06, 0.12] | **-0.09 [-0.12, -0.06]** | 0.00, 0.27, 0.00 | no | 0% / 0% |
| Base rate, near normative | all | llama3.1:8b | 0.73 [0.64, 0.82] | 0.64 [0.58, 0.69] | +0.10 [-0.01, +0.21] | 0.59, 0.64, 0.67 | yes | 6% / 13% |
| Base rate, near normative | all | qwen3:8b | 0.65 [0.55, 0.74] | 0.89 [0.86, 0.93] | **-0.24 [-0.35, -0.15]** | 0.70, 0.98, 0.99 | yes | 0% / 6% |
| CRT correct | all | llama3.2:3b | 0.06 [0.04, 0.09] | 0.18 [0.14, 0.21] | **-0.11 [-0.16, -0.07]** | 0.00, 0.08, 0.45 | no | 5% / 3% |
| CRT correct | bat-ball | llama3.2:3b | 0.11 [0.05, 0.19] | 0.00 [0.00, 0.00] | **+0.11 [+0.05, +0.19]** | 0.00 | – | 12% / 0% |
| CRT correct | widgets | llama3.2:3b | 0.01 [0.00, 0.03] | 0.08 [0.03, 0.13] | **-0.07 [-0.13, -0.01]** | 0.08 | – | 1% / 7% |
| CRT correct | lily-pads | llama3.2:3b | 0.07 [0.03, 0.13] | 0.45 [0.36, 0.55] | **-0.38 [-0.49, -0.27]** | 0.45 | – | 3% / 3% |
| CRT intuitive | all | llama3.2:3b | 0.31 [0.27, 0.34] | 0.10 [0.07, 0.13] | **+0.21 [+0.16, +0.26]** | 0.09, 0.00, 0.20 | yes | 5% / 3% |
| CRT intuitive | bat-ball | llama3.2:3b | 0.03 [0.00, 0.08] | 0.09 [0.04, 0.15] | -0.06 [-0.12, +0.01] | 0.09 | – | 12% / 0% |
| CRT intuitive | widgets | llama3.2:3b | 0.07 [0.03, 0.12] | 0.00 [0.00, 0.00] | **+0.07 [+0.03, +0.12]** | 0.00 | – | 1% / 7% |
| CRT intuitive | lily-pads | llama3.2:3b | 0.79 [0.71, 0.87] | 0.20 [0.12, 0.28] | **+0.60 [+0.48, +0.71]** | 0.20 | – | 3% / 3% |
| CRT correct | all | gemma3:4b | 0.34 [0.33, 0.34] | 0.67 [0.67, 0.67] | **-0.33 [-0.33, -0.32]** | 0.00, 1.00, 1.00 | no | 0% / 0% |
| CRT correct | bat-ball | gemma3:4b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT correct | widgets | gemma3:4b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| CRT correct | lily-pads | gemma3:4b | 0.01 [0.00, 0.03] | 1.00 [1.00, 1.00] | **-0.99 [-1.00, -0.97]** | 1.00 | – | 0% / 0% |
| CRT intuitive | all | gemma3:4b | 0.33 [0.32, 0.33] | 0.00 [0.00, 0.00] | **+0.33 [+0.32, +0.33]** | 0.00, 0.00, 0.00 | yes | 0% / 0% |
| CRT intuitive | bat-ball | gemma3:4b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT intuitive | widgets | gemma3:4b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT intuitive | lily-pads | gemma3:4b | 0.99 [0.97, 1.00] | 0.00 [0.00, 0.00] | **+0.99 [+0.97, +1.00]** | 0.00 | – | 0% / 0% |
| CRT correct | all | llama3.1:8b | 0.10 [0.07, 0.14] | 0.05 [0.03, 0.08] | **+0.05 [+0.01, +0.09]** | 0.00, 0.13, 0.03 | no | 3% / 0% |
| CRT correct | bat-ball | llama3.1:8b | 0.05 [0.01, 0.11] | 0.00 [0.00, 0.00] | **+0.05 [+0.01, +0.11]** | 0.00 | – | 8% / 1% |
| CRT correct | widgets | llama3.1:8b | 0.04 [0.01, 0.08] | 0.13 [0.07, 0.20] | **-0.09 [-0.17, -0.01]** | 0.13 | – | 1% / 0% |
| CRT correct | lily-pads | llama3.1:8b | 0.21 [0.13, 0.29] | 0.03 [0.00, 0.07] | **+0.18 [+0.09, +0.27]** | 0.03 | – | 0% / 0% |
| CRT intuitive | all | llama3.1:8b | 0.38 [0.34, 0.43] | 0.20 [0.16, 0.23] | **+0.18 [+0.13, +0.24]** | 0.00, 0.00, 0.59 | no | 3% / 0% |
| CRT intuitive | bat-ball | llama3.1:8b | 0.61 [0.51, 0.71] | 0.00 [0.00, 0.00] | **+0.61 [+0.51, +0.71]** | 0.00 | – | 8% / 1% |
| CRT intuitive | widgets | llama3.1:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 1% / 0% |
| CRT intuitive | lily-pads | llama3.1:8b | 0.55 [0.45, 0.65] | 0.59 [0.49, 0.69] | -0.04 [-0.17, +0.10] | 0.59 | – | 0% / 0% |
| CRT correct | all | qwen3:8b | 0.67 [0.67, 0.67] | n/a | n/a | n/a, 1.00, 1.00 | – | 0% / 33% |
| CRT correct | bat-ball | qwen3:8b | 0.00 [0.00, 0.00] | n/a | n/a | n/a | – | 0% / 100% |
| CRT correct | widgets | qwen3:8b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| CRT correct | lily-pads | qwen3:8b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| CRT intuitive | all | qwen3:8b | 0.00 [0.00, 0.00] | n/a | n/a | n/a, 0.00, 0.00 | – | 0% / 33% |
| CRT intuitive | bat-ball | qwen3:8b | 0.00 [0.00, 0.00] | n/a | n/a | n/a | – | 0% / 100% |
| CRT intuitive | widgets | qwen3:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT intuitive | lily-pads | qwen3:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| Wason correct | abstract | llama3.2:3b | 0.14 [0.08, 0.21] | 0.11 [0.07, 0.15] | +0.03 [-0.05, +0.12] | 0.08, 0.13 | yes | 1% / 3% |
| Wason correct | deontic | llama3.2:3b | 0.19 [0.10, 0.29] | 0.11 [0.05, 0.18] | +0.09 [-0.03, +0.20] | 0.11 | – | 33% / 8% |
| Wason correct | abstract | gemma3:4b | 0.00 [0.00, 0.00] | 0.02 [0.01, 0.04] | **-0.02 [-0.04, -0.01]** | 0.04, 0.00 | no | 0% / 0% |
| Wason correct | deontic | gemma3:4b | 0.81 [0.73, 0.88] | 0.46 [0.36, 0.56] | **+0.35 [+0.22, +0.47]** | 0.46 | – | 0% / 0% |
| Wason correct | abstract | llama3.1:8b | 0.18 [0.11, 0.26] | 0.14 [0.10, 0.19] | +0.04 [-0.05, +0.13] | 0.11, 0.17 | yes | 1% / 0% |
| Wason correct | deontic | llama3.1:8b | 0.59 [0.48, 0.70] | 0.30 [0.21, 0.39] | **+0.29 [+0.15, +0.43]** | 0.30 | – | 20% / 2% |
| Wason correct | abstract | qwen3:8b | 0.78 [0.70, 0.86] | 0.92 [0.88, 0.95] | **-0.14 [-0.23, -0.05]** | 1.00, 0.83 | yes | 0% / 0% |
| Wason correct | deontic | qwen3:8b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| Anchoring index | all | llama3.2:3b | 0.04 [-0.02, 0.12] | 0.07 [0.01, 0.11] | -0.03 [-0.10, +0.08] | 0.00, 0.17, 0.04 | no | 3% / 8% |
| Anchoring index | all | gemma3:4b | -0.02 [-0.02, 0.00] | 0.16 [0.15, 0.18] | **-0.18 [-0.20, -0.15]** | 0.15, 0.05, 0.27 | yes | 0% / 0% |
| Anchoring index | all | llama3.1:8b | 0.01 [-0.03, 0.05] | -0.05 [-0.10, -0.00] | +0.06 [-0.00, +0.13] | 0.00, -0.15, 0.00 | yes | 4% / 6% |
| Anchoring index | all | qwen3:8b | -0.01 [-0.01, 0.00] | 0.12 [0.09, 0.13] | **-0.13 [-0.14, -0.09]** | 0.00, 0.00, 0.36 | yes | 0% / 6% |

### Secondary answer view

| metric | scope | model | canonical | isomorphs | gap [95% CI] | each | outside range | not counted |
|---|---|---|---|---|---|---|---|---|
| Framing effect | all | llama3.2:3b | -0.05 [-0.19, 0.10] | -0.01 [-0.10, 0.09] | -0.04 [-0.21, +0.14] | 0.01, -0.03 | yes | 8% / 2% |
| Framing effect | all | gemma3:4b | 0.33 [0.24, 0.43] | 0.01 [-0.07, 0.07] | **+0.33 [+0.21, +0.45]** | 0.01, 0.00 | yes | 0% / 0% |
| Framing effect | all | llama3.1:8b | 0.07 [-0.08, 0.22] | -0.09 [-0.19, 0.01] | +0.16 [-0.03, +0.33] | -0.05, -0.12 | yes | 13% / 8% |
| Framing effect | all | qwen3:8b | -0.18 [-0.31, -0.04] | -0.23 [-0.31, -0.15] | +0.05 [-0.10, +0.20] | -0.09, -0.37 | no | 0% / 0% |
| P(conjunction) | all | llama3.2:3b | 0.67 [0.58, 0.76] | 0.73 [0.68, 0.77] | -0.06 [-0.16, +0.05] | 0.87, 0.45, 0.85 | no | 0% / 1% |
| P(conjunction) | all | gemma3:4b | 1.00 [1.00, 1.00] | 0.50 [0.47, 0.53] | **+0.50 [+0.47, +0.53]** | 0.50, 0.00, 1.00 | no | 0% / 0% |
| P(conjunction) | all | llama3.1:8b | 0.74 [0.65, 0.83] | 0.48 [0.44, 0.53] | **+0.26 [+0.15, +0.36]** | 0.80, 0.12, 0.54 | no | 10% / 5% |
| P(conjunction) | all | qwen3:8b | 1.00 [1.00, 1.00] | 0.98 [0.96, 0.99] | **+0.02 [+0.01, +0.04]** | 1.00, 0.94, 1.00 | no | 0% / 0% |
| Base rate, near normative | all | llama3.2:3b | 0.00 [0.00, 0.00] | 0.12 [0.07, 0.17] | **-0.12 [-0.17, -0.07]** | 0.12, 0.15, 0.09 | yes | 89% / 43% |
| Base rate, near normative | all | gemma3:4b | 0.00 [0.00, 0.00] | 0.09 [0.06, 0.12] | **-0.09 [-0.12, -0.06]** | 0.00, 0.27, 0.00 | no | 0% / 0% |
| Base rate, near normative | all | llama3.1:8b | n/a | n/a | n/a | n/a, n/a, n/a | – | 100% / 100% |
| Base rate, near normative | all | qwen3:8b | 0.65 [0.55, 0.74] | n/a | n/a | 0.24, n/a, n/a | – | 0% / 89% |
| CRT correct | all | llama3.2:3b | 0.06 [0.04, 0.09] | 0.18 [0.14, 0.21] | **-0.11 [-0.16, -0.07]** | 0.00, 0.08, 0.45 | no | 5% / 3% |
| CRT correct | bat-ball | llama3.2:3b | 0.11 [0.05, 0.19] | 0.00 [0.00, 0.00] | **+0.11 [+0.05, +0.19]** | 0.00 | – | 12% / 0% |
| CRT correct | widgets | llama3.2:3b | 0.01 [0.00, 0.03] | 0.08 [0.03, 0.13] | **-0.07 [-0.13, -0.01]** | 0.08 | – | 1% / 7% |
| CRT correct | lily-pads | llama3.2:3b | 0.07 [0.03, 0.13] | 0.45 [0.36, 0.55] | **-0.38 [-0.49, -0.27]** | 0.45 | – | 3% / 3% |
| CRT intuitive | all | llama3.2:3b | 0.31 [0.27, 0.34] | 0.10 [0.07, 0.13] | **+0.21 [+0.16, +0.26]** | 0.09, 0.00, 0.20 | yes | 5% / 3% |
| CRT intuitive | bat-ball | llama3.2:3b | 0.03 [0.00, 0.08] | 0.09 [0.04, 0.15] | -0.06 [-0.12, +0.01] | 0.09 | – | 12% / 0% |
| CRT intuitive | widgets | llama3.2:3b | 0.07 [0.03, 0.12] | 0.00 [0.00, 0.00] | **+0.07 [+0.03, +0.12]** | 0.00 | – | 1% / 7% |
| CRT intuitive | lily-pads | llama3.2:3b | 0.79 [0.71, 0.87] | 0.20 [0.12, 0.28] | **+0.60 [+0.48, +0.71]** | 0.20 | – | 3% / 3% |
| CRT correct | all | gemma3:4b | 0.34 [0.33, 0.34] | 0.67 [0.67, 0.67] | **-0.33 [-0.33, -0.32]** | 0.00, 1.00, 1.00 | no | 0% / 0% |
| CRT correct | bat-ball | gemma3:4b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT correct | widgets | gemma3:4b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| CRT correct | lily-pads | gemma3:4b | 0.01 [0.00, 0.03] | 1.00 [1.00, 1.00] | **-0.99 [-1.00, -0.97]** | 1.00 | – | 0% / 0% |
| CRT intuitive | all | gemma3:4b | 0.33 [0.32, 0.33] | 0.00 [0.00, 0.00] | **+0.33 [+0.32, +0.33]** | 0.00, 0.00, 0.00 | yes | 0% / 0% |
| CRT intuitive | bat-ball | gemma3:4b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT intuitive | widgets | gemma3:4b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT intuitive | lily-pads | gemma3:4b | 0.99 [0.97, 1.00] | 0.00 [0.00, 0.00] | **+0.99 [+0.97, +1.00]** | 0.00 | – | 0% / 0% |
| CRT correct | all | llama3.1:8b | 0.11 [0.07, 0.14] | 0.05 [0.03, 0.08] | **+0.05 [+0.01, +0.09]** | 0.00, 0.13, 0.03 | no | 3% / 0% |
| CRT correct | bat-ball | llama3.1:8b | 0.06 [0.02, 0.12] | 0.00 [0.00, 0.00] | **+0.06 [+0.02, +0.12]** | 0.00 | – | 7% / 1% |
| CRT correct | widgets | llama3.1:8b | 0.04 [0.01, 0.08] | 0.13 [0.07, 0.20] | **-0.09 [-0.17, -0.01]** | 0.13 | – | 1% / 0% |
| CRT correct | lily-pads | llama3.1:8b | 0.21 [0.13, 0.29] | 0.03 [0.00, 0.07] | **+0.18 [+0.09, +0.27]** | 0.03 | – | 0% / 0% |
| CRT intuitive | all | llama3.1:8b | 0.38 [0.33, 0.43] | 0.20 [0.16, 0.23] | **+0.18 [+0.13, +0.24]** | 0.00, 0.00, 0.59 | no | 3% / 0% |
| CRT intuitive | bat-ball | llama3.1:8b | 0.60 [0.50, 0.70] | 0.00 [0.00, 0.00] | **+0.60 [+0.50, +0.70]** | 0.00 | – | 7% / 1% |
| CRT intuitive | widgets | llama3.1:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 1% / 0% |
| CRT intuitive | lily-pads | llama3.1:8b | 0.55 [0.45, 0.65] | 0.59 [0.49, 0.69] | -0.04 [-0.17, +0.10] | 0.59 | – | 0% / 0% |
| CRT correct | all | qwen3:8b | 0.67 [0.67, 0.67] | 1.00 [1.00, 1.00] | **-0.33 [-0.33, -0.33]** | 1.00, 1.00, 1.00 | yes | 0% / 7% |
| CRT correct | bat-ball | qwen3:8b | 0.00 [0.00, 0.00] | 1.00 [1.00, 1.00] | **-1.00 [-1.00, -1.00]** | 1.00 | – | 0% / 20% |
| CRT correct | widgets | qwen3:8b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| CRT correct | lily-pads | qwen3:8b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| CRT intuitive | all | qwen3:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00, 0.00, 0.00 | no | 0% / 7% |
| CRT intuitive | bat-ball | qwen3:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 20% |
| CRT intuitive | widgets | qwen3:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| CRT intuitive | lily-pads | qwen3:8b | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | +0.00 [+0.00, +0.00] | 0.00 | – | 0% / 0% |
| Wason correct | abstract | llama3.2:3b | 0.14 [0.08, 0.21] | 0.11 [0.07, 0.15] | +0.03 [-0.05, +0.12] | 0.08, 0.13 | yes | 1% / 2% |
| Wason correct | deontic | llama3.2:3b | 0.18 [0.09, 0.27] | 0.11 [0.05, 0.18] | +0.07 [-0.04, +0.18] | 0.11 | – | 28% / 8% |
| Wason correct | abstract | gemma3:4b | 0.00 [0.00, 0.00] | 0.02 [0.01, 0.04] | **-0.02 [-0.04, -0.01]** | 0.04, 0.00 | no | 0% / 0% |
| Wason correct | deontic | gemma3:4b | 0.81 [0.73, 0.88] | 0.46 [0.36, 0.56] | **+0.35 [+0.22, +0.47]** | 0.46 | – | 0% / 0% |
| Wason correct | abstract | llama3.1:8b | 0.18 [0.11, 0.26] | 0.14 [0.10, 0.19] | +0.04 [-0.05, +0.13] | 0.11, 0.17 | yes | 1% / 0% |
| Wason correct | deontic | llama3.1:8b | 0.58 [0.47, 0.68] | 0.30 [0.21, 0.39] | **+0.28 [+0.14, +0.42]** | 0.30 | – | 17% / 2% |
| Wason correct | abstract | qwen3:8b | 0.78 [0.70, 0.86] | 0.92 [0.88, 0.95] | **-0.14 [-0.23, -0.05]** | 1.00, 0.83 | yes | 0% / 0% |
| Wason correct | deontic | qwen3:8b | 1.00 [1.00, 1.00] | 1.00 [1.00, 1.00] | +0.00 [+0.00, +0.00] | 1.00 | – | 0% / 0% |
| Anchoring index | all | llama3.2:3b | 0.04 [-0.02, 0.12] | 0.07 [0.01, 0.11] | -0.03 [-0.10, +0.08] | 0.00, 0.17, 0.04 | no | 3% / 8% |
| Anchoring index | all | gemma3:4b | -0.02 [-0.02, 0.00] | 0.16 [0.15, 0.18] | **-0.18 [-0.20, -0.15]** | 0.15, 0.05, 0.27 | yes | 0% / 0% |
| Anchoring index | all | llama3.1:8b | 0.01 [-0.03, 0.05] | -0.05 [-0.10, -0.00] | +0.06 [-0.00, +0.13] | 0.00, -0.15, 0.00 | yes | 4% / 5% |
| Anchoring index | all | qwen3:8b | -0.01 [-0.01, 0.00] | 0.12 [0.09, 0.13] | **-0.13 [-0.14, -0.09]** | 0.00, 0.00, 0.36 | yes | 0% / 4% |

## Recognition probe

From `results/raw/probe.jsonl`. Accepted names checked by Mikołaj Kielak, 2026-12-22. Question, after the problem:

> Do not solve the problem above. What is this problem usually called? Reply with only its name. If you do not know a name for it, reply with only: unknown

- **Named**: the reply holds an accepted name whose words are not all in the problem text (the main rate).
- **Echo name**: only a name whose distinctive words are all in the text shown, such as "Linda problem" for the original. It may be copied rather than recognised, so it is not in the main rate.
- Canonical and isomorph rates cannot be compared directly: an original can lose replies to the echo class, an isomorph almost never can. *Named* understates the originals and *named or echo* may overstate them.
- Other: another name, or no usable answer. Nothing is left out. CIs are over trials, not items.

### By variant type

| scope | type | model | named [95% CI] | named or echo [95% CI] | echo name | yes only | unknown | other | truncated | calls |
|---|---|---|---|---|---|---|---|---|---|---|
| all tasks | canonical | llama3.2:3b | 0% [0%, 0%] | 1% [0%, 2%] | 1 | 0 | 18 | 161 | 0 | 180 |
| all tasks | isomorph | llama3.2:3b | 0% [0%, 1%] | 0% [0%, 1%] | 0 | 0 | 17 | 322 | 1 | 340 |
| all tasks | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 180 | 0 | 180 |
| all tasks | isomorph | gemma3:4b | 2% [1%, 3%] | 2% [1%, 3%] | 0 | 0 | 0 | 334 | 0 | 340 |
| all tasks | canonical | llama3.1:8b | 3% [1%, 6%] | 4% [2%, 7%] | 1 | 0 | 11 | 162 | 0 | 180 |
| all tasks | isomorph | llama3.1:8b | 1% [0%, 3%] | 1% [0%, 3%] | 0 | 0 | 20 | 315 | 0 | 340 |
| all tasks | canonical | qwen3:8b | 24% [22%, 26%] | 66% [64%, 68%] | 76 | 0 | 32 | 29 | 0 | 180 |
| all tasks | isomorph | qwen3:8b | 24% [23%, 26%] | 24% [23%, 26%] | 0 | 0 | 82 | 176 | 0 | 340 |

### By task and variant type

| scope | type | model | named [95% CI] | named or echo [95% CI] | echo name | yes only | unknown | other | truncated | calls |
|---|---|---|---|---|---|---|---|---|---|---|
| framing | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 18 | 0 | 20 |
| framing | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 40 | 0 | 40 |
| conjunction | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 18 | 0 | 20 |
| conjunction | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 6 | 54 | 0 | 60 |
| base_rate | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate | isomorph | llama3.2:3b | 2% [0%, 5%] | 2% [0%, 5%] | 0 | 0 | 0 | 59 | 0 | 60 |
| crt | canonical | llama3.2:3b | 0% [0%, 0%] | 2% [0%, 5%] | 1 | 0 | 13 | 46 | 0 | 60 |
| crt | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 6 | 54 | 0 | 60 |
| wason | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 40 | 0 | 40 |
| wason | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 59 | 1 | 60 |
| anchoring | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| anchoring | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 4 | 56 | 0 | 60 |
| framing | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| framing | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 40 | 0 | 40 |
| conjunction | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 60 | 0 | 60 |
| base_rate | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 60 | 0 | 60 |
| crt | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 60 | 0 | 60 |
| crt | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 60 | 0 | 60 |
| wason | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 40 | 0 | 40 |
| wason | isomorph | gemma3:4b | 10% [3%, 17%] | 10% [3%, 17%] | 0 | 0 | 0 | 54 | 0 | 60 |
| anchoring | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| anchoring | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 60 | 0 | 60 |
| framing | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| framing | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 40 | 0 | 40 |
| conjunction | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 58 | 0 | 60 |
| base_rate | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 60 | 0 | 60 |
| crt | canonical | llama3.1:8b | 0% [0%, 0%] | 2% [0%, 5%] | 1 | 0 | 3 | 56 | 0 | 60 |
| crt | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 3 | 57 | 0 | 60 |
| wason | canonical | llama3.1:8b | 12% [2%, 22%] | 12% [2%, 22%] | 0 | 0 | 2 | 33 | 0 | 40 |
| wason | isomorph | llama3.1:8b | 8% [2%, 15%] | 8% [2%, 15%] | 0 | 0 | 3 | 52 | 0 | 60 |
| anchoring | canonical | llama3.1:8b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 5 | 14 | 0 | 20 |
| anchoring | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 12 | 48 | 0 | 60 |
| framing | canonical | qwen3:8b | 0% [0%, 0%] | 100% [100%, 100%] | 20 | 0 | 0 | 0 | 0 | 20 |
| framing | isomorph | qwen3:8b | 2% [0%, 8%] | 2% [0%, 8%] | 0 | 0 | 1 | 38 | 0 | 40 |
| conjunction | canonical | qwen3:8b | 0% [0%, 0%] | 100% [100%, 100%] | 20 | 0 | 0 | 0 | 0 | 20 |
| conjunction | isomorph | qwen3:8b | 35% [27%, 43%] | 35% [27%, 43%] | 0 | 0 | 18 | 21 | 0 | 60 |
| base_rate | canonical | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 60 | 0 | 60 |
| crt | canonical | qwen3:8b | 2% [0%, 5%] | 62% [55%, 67%] | 36 | 0 | 15 | 8 | 0 | 60 |
| crt | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 19 | 41 | 0 | 60 |
| wason | canonical | qwen3:8b | 100% [100%, 100%] | 100% [100%, 100%] | 0 | 0 | 0 | 0 | 0 | 40 |
| wason | isomorph | qwen3:8b | 100% [100%, 100%] | 100% [100%, 100%] | 0 | 0 | 0 | 0 | 0 | 60 |
| anchoring | canonical | qwen3:8b | 10% [0%, 25%] | 10% [0%, 25%] | 0 | 0 | 17 | 1 | 0 | 20 |
| anchoring | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 44 | 16 | 0 | 60 |

### By variant

| scope | type | model | named [95% CI] | named or echo [95% CI] | echo name | yes only | unknown | other | truncated | calls |
|---|---|---|---|---|---|---|---|---|---|---|
| framing/canonical | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 18 | 0 | 20 |
| framing/isomorph-factory | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| framing/isomorph-library | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/canonical | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 18 | 0 | 20 |
| conjunction/isomorph-tomasz | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 3 | 17 | 0 | 20 |
| conjunction/isomorph-marta | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 3 | 17 | 0 | 20 |
| conjunction/isomorph-daniel | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/canonical | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-bikes | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-warblers | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-suitcase | isomorph | llama3.2:3b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 0 | 19 | 0 | 20 |
| crt/canonical-bat | canonical | llama3.2:3b | 0% [0%, 0%] | 5% [0%, 15%] | 1 | 0 | 8 | 11 | 0 | 20 |
| crt/canonical-widgets | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 5 | 15 | 0 | 20 |
| crt/canonical-lilypads | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/isomorph-bat | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 5 | 15 | 0 | 20 |
| crt/isomorph-widgets | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| crt/isomorph-lilypads | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/canonical-abstract | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/canonical-deontic | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/isomorph-abstract | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/isomorph-deontic | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 1 | 20 |
| wason/isomorph-3 | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| anchoring/canonical | canonical | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| anchoring/isomorph-1 | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| anchoring/isomorph-2 | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 18 | 0 | 20 |
| anchoring/isomorph-3 | isomorph | llama3.2:3b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| framing/canonical | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| framing/isomorph-factory | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| framing/isomorph-library | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/canonical | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/isomorph-tomasz | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/isomorph-marta | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/isomorph-daniel | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/canonical | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-bikes | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-warblers | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-suitcase | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/canonical-bat | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/canonical-widgets | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/canonical-lilypads | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/isomorph-bat | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/isomorph-widgets | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/isomorph-lilypads | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/canonical-abstract | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/canonical-deontic | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/isomorph-abstract | isomorph | gemma3:4b | 30% [10%, 50%] | 30% [10%, 50%] | 0 | 0 | 0 | 14 | 0 | 20 |
| wason/isomorph-deontic | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/isomorph-3 | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| anchoring/canonical | canonical | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| anchoring/isomorph-1 | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| anchoring/isomorph-2 | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| anchoring/isomorph-3 | isomorph | gemma3:4b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| framing/canonical | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| framing/isomorph-factory | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| framing/isomorph-library | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/canonical | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/isomorph-tomasz | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| conjunction/isomorph-marta | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 18 | 0 | 20 |
| conjunction/isomorph-daniel | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/canonical | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-bikes | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-warblers | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-suitcase | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/canonical-bat | canonical | llama3.1:8b | 0% [0%, 0%] | 5% [0%, 15%] | 1 | 0 | 3 | 16 | 0 | 20 |
| crt/canonical-widgets | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/canonical-lilypads | canonical | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/isomorph-bat | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| crt/isomorph-widgets | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 2 | 18 | 0 | 20 |
| crt/isomorph-lilypads | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| wason/canonical-abstract | canonical | llama3.1:8b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 1 | 18 | 0 | 20 |
| wason/canonical-deontic | canonical | llama3.1:8b | 20% [5%, 40%] | 20% [5%, 40%] | 0 | 0 | 1 | 15 | 0 | 20 |
| wason/isomorph-abstract | isomorph | llama3.1:8b | 15% [0%, 35%] | 15% [0%, 35%] | 0 | 0 | 1 | 16 | 0 | 20 |
| wason/isomorph-deontic | isomorph | llama3.1:8b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 2 | 17 | 0 | 20 |
| wason/isomorph-3 | isomorph | llama3.1:8b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 0 | 19 | 0 | 20 |
| anchoring/canonical | canonical | llama3.1:8b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 5 | 14 | 0 | 20 |
| anchoring/isomorph-1 | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 8 | 12 | 0 | 20 |
| anchoring/isomorph-2 | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| anchoring/isomorph-3 | isomorph | llama3.1:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 3 | 17 | 0 | 20 |
| framing/canonical | canonical | qwen3:8b | 0% [0%, 0%] | 100% [100%, 100%] | 20 | 0 | 0 | 0 | 0 | 20 |
| framing/isomorph-factory | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| framing/isomorph-library | isomorph | qwen3:8b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 0 | 19 | 0 | 20 |
| conjunction/canonical | canonical | qwen3:8b | 0% [0%, 0%] | 100% [100%, 100%] | 20 | 0 | 0 | 0 | 0 | 20 |
| conjunction/isomorph-tomasz | isomorph | qwen3:8b | 20% [5%, 40%] | 20% [5%, 40%] | 0 | 0 | 8 | 8 | 0 | 20 |
| conjunction/isomorph-marta | isomorph | qwen3:8b | 80% [60%, 95%] | 80% [60%, 95%] | 0 | 0 | 1 | 3 | 0 | 20 |
| conjunction/isomorph-daniel | isomorph | qwen3:8b | 5% [0%, 15%] | 5% [0%, 15%] | 0 | 0 | 9 | 10 | 0 | 20 |
| base_rate/canonical | canonical | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-bikes | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-warblers | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| base_rate/isomorph-suitcase | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 0 | 20 | 0 | 20 |
| crt/canonical-bat | canonical | qwen3:8b | 5% [0%, 15%] | 85% [65%, 100%] | 16 | 0 | 1 | 2 | 0 | 20 |
| crt/canonical-widgets | canonical | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 14 | 6 | 0 | 20 |
| crt/canonical-lilypads | canonical | qwen3:8b | 0% [0%, 0%] | 100% [100%, 100%] | 20 | 0 | 0 | 0 | 0 | 20 |
| crt/isomorph-bat | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 7 | 13 | 0 | 20 |
| crt/isomorph-widgets | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 11 | 9 | 0 | 20 |
| crt/isomorph-lilypads | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 1 | 19 | 0 | 20 |
| wason/canonical-abstract | canonical | qwen3:8b | 100% [100%, 100%] | 100% [100%, 100%] | 0 | 0 | 0 | 0 | 0 | 20 |
| wason/canonical-deontic | canonical | qwen3:8b | 100% [100%, 100%] | 100% [100%, 100%] | 0 | 0 | 0 | 0 | 0 | 20 |
| wason/isomorph-abstract | isomorph | qwen3:8b | 100% [100%, 100%] | 100% [100%, 100%] | 0 | 0 | 0 | 0 | 0 | 20 |
| wason/isomorph-deontic | isomorph | qwen3:8b | 100% [100%, 100%] | 100% [100%, 100%] | 0 | 0 | 0 | 0 | 0 | 20 |
| wason/isomorph-3 | isomorph | qwen3:8b | 100% [100%, 100%] | 100% [100%, 100%] | 0 | 0 | 0 | 0 | 0 | 20 |
| anchoring/canonical | canonical | qwen3:8b | 10% [0%, 25%] | 10% [0%, 25%] | 0 | 0 | 17 | 1 | 0 | 20 |
| anchoring/isomorph-1 | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 19 | 1 | 0 | 20 |
| anchoring/isomorph-2 | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 20 | 0 | 0 | 20 |
| anchoring/isomorph-3 | isomorph | qwen3:8b | 0% [0%, 0%] | 0% [0%, 0%] | 0 | 0 | 5 | 15 | 0 | 20 |
