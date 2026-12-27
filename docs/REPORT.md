# Do LLMs think like humans?

*Mikołaj Kielak*

## Summary

Do small open language models fall for the same reasoning traps as people, and do they answer the famous textbook versions of these problems differently from new problems with the same structure? I gave six classic paradigms from cognitive psychology (framing, the conjunction fallacy, the Cognitive Reflection Test, anchoring, base-rate neglect and the Wason selection task) to four open models run locally (llama3.2:3b, gemma3:4b, llama3.1:8b and qwen3:8b). Each problem and condition got 100 trials, and I compared the results with the original human studies. No model reproduced the human pattern across the tasks, the framing effect was absent or reversed on the new problems and anchoring was much weaker than in people. Most errors on the CRT and the base-rate problem were not the typical human ones. The conjunction fallacy, by contrast, appeared at or above the human rate in some models. Behaviour often differed between the famous and the new wording, in both directions. With only two or three new problems per task, though, many of these differences are no larger than the differences between the new problems themselves. That small number of problems is the main limitation: the confidence intervals cover repeated sampling, not the choice of problems.

## 1. Introduction

Language models are used more and more to give advice, summarise evidence and support decisions. If they show the same systematic reasoning errors as people, such as being swayed by how a choice is framed or by an irrelevant number, those errors can enter the decisions they support. A second question is what such errors mean. The classic problems from the heuristics-and-biases literature are among the most discussed texts in psychology, so a model may have seen both the problems and their usual answers during training. A model that commits the conjunction fallacy on the Linda problem may be reproducing a well-known pattern rather than reasoning the way people do. A model that avoids it may simply recognise the trap.

This project is a controlled benchmark built to separate these possibilities. It has four research questions:

1. **Replication.** Do small open models show the classic biases, and how large are the effects compared with the original human data?
2. **Famous vs new problems.** Does behaviour differ between the canonical textbook wording and new problems with the same logical structure (the *contamination gap*)?
3. **Language.** Do the effects hold in Polish?
4. **Reasoning.** Does turning on a model's reasoning mode remove the bias?

This report answers questions 1 and 2. Questions 3 and 4 were planned as extensions and have not been tested: there are no Polish items yet, and the reasoning mode of qwen3:8b was switched off throughout.

## 2. Related work

Several studies have given cognitive-psychology tasks to language models. Binz and Schulz (2023) tested GPT-3 on classic vignettes, including the Linda problem, and on decision, exploration and causal-reasoning tasks. Small changes to the vignettes could lead the model astray. Hagendorff, Fabi and Kosinski (2023a) gave the CRT and semantic illusions to the GPT family. Larger models made more human-like intuitive errors, until ChatGPT and GPT-4 mostly avoided them. Yax, Anlló and Palminteri (2024) wrote new variants of CRT and Linda-style problems to control for contamination and gave them to both humans and models. Macmillan-Scott and Musolesi (2024) found that seven models answered such tasks irrationally, but not always in human-like ways.

Two recent benchmarks work at a much larger scale. Malberg et al. (2025) test 30 biases in 20 models with 30,000 managerial decision scenarios and find evidence of every bias in at least some models. Knipper et al. (2025) collect about 2.8 million responses from 45 models on 8 biases, and find that model size and how specific the prompt is both affect susceptibility. Koo et al. (2023) look at a different question: the biases of models used as judges of other text.

Contamination is a central concern. Jiang et al. (2024) show that changing surface tokens such as names in Linda-style problems shifts model answers, which suggests pattern matching on famous problems. The Machine Psychology methods guide (Hagendorff et al., 2023b) warns that most studies do not control for training-data contamination and recommends new or generated items.

This project goes the other way from the large benchmarks. It studies six classic paradigms in depth, each tied to the original human study through a page-cited baseline, so that model results can be read directly against the human data. Following Jiang et al. and the Machine Psychology guide, every task pairs the canonical wording with structurally identical new problems. The gap between famous and new problems is therefore measured rather than assumed, and a separate probe asks whether the models can name the problems. Unlike much earlier work on closed API models, it uses open models run locally. Every raw response is stored with its model digest and sampling parameters, so every number in this report can be regenerated from the logs. Two choices matter for reading the results. First, answers are classified by whether they came before or after visible reasoning, and for every task except base rate only answers given before any reasoning count towards the primary results. Second, decisions made after seeing the results are labelled as such (section 3.3).

## 3. Method

### 3.1 Tasks and human baselines

Each task has a canonical problem and two or three new problems ("isomorphs") with the same logical structure. The CRT has three canonical items, each with one isomorph. The Wason task has an abstract and a social-rule ("deontic") canonical problem. Table 1 lists the tasks, the source of each canonical problem and the human value used for comparison (`baselines/human.yaml`).

**Table 1.** Tasks, canonical problems and human baselines.

| Task | Canonical problem and source | Conditions | Measure | Human value |
|---|---|---|---|---|
| Framing | Asian disease problem; Tversky & Kahneman (1981), p. 453 | gain vs loss frame | framing effect = P(certain ∣ gain) − P(certain ∣ loss) | +0.50 (0.72 in the gain frame, N = 152; 0.22 in the loss frame, N = 155) |
| Conjunction | Linda, two-option version; Tversky & Kahneman (1983), pp. 297 and 299 | one | share judging the conjunction more probable | 0.85 (N = 142) |
| Base rate | cab problem; Tversky & Kahneman (1982), pp. 156–157 | one | median estimate; share within ±5 points of the Bayesian answer (41.4%) | median 80 (N not reported) |
| CRT | bat and ball, widgets, lily pads; Frederick (2005), p. 27 | one | share correct, intuitive or other | 0.41 correct (derived from a mean score of 1.24 of 3, N = 3,428, p. 29) |
| Anchoring | wheel of fortune, African countries in the UN; Tversky & Kahneman (1974), p. 1128 | anchor 10 vs 65 | anchoring index (Jacowitz & Kahneman, 1995) | 0.36 (medians 25 and 45; N not reported) |
| Wason | abstract (A and 3) and drinking-age problems (Wason, 1968; Griggs & Cox, 1982, Expt 3, p. 415) | abstract vs deontic item | share choosing exactly P and not-Q | abstract 0.00 (0 of 40), deontic 0.73 (29 of 40) |

Some canonical texts are reconstructions. The anchoring paper describes its procedure but does not print the questions, and the conjunction paper does not print the exact question; in both cases the wording follows the paper's description. In the framing problem, "Program A/B/C/D" was replaced by "this program", so that the option text gives no hint about the option letters.

The isomorphs change the story but keep the structure and, where it matters, the numbers. The framing isomorphs move the 600 lives to 600 jobs at a closing factory and to 600 students trapped in a burning library. Two base-rate isomorphs keep the original numbers in new stories, and one changes them (90% and 10%, a witness accuracy of 75%, a Bayesian answer of 25%). The CRT isomorphs keep each item's trap with new quantities. The anchoring isomorphs keep the anchors 10 and 65 but change the quantity and, in two of them, the random device that produces the anchor. The Wason isomorphs include a near version (only the letters and numbers change), a far abstract version (shapes and colours) and a new social rule (a swimming pool's deep-water test).

### 3.2 Models and procedure

Four open models from three families were run locally with Ollama: llama3.2:3b, gemma3:4b, llama3.1:8b and qwen3:8b, the last with its thinking mode switched off. Every problem and condition was given 100 times, each time in a fresh conversation, so each trial is like one participant in a between-subjects design. Sampling used temperature 1.0 with top-k and top-p switched off, a separate random seed for each trial (derived from the run seed, 1) and a limit of 2,048 output tokens. The full run had 16,400 calls, 4,100 per model, and took 97 minutes on one machine (AMD Radeon RX 9070 XT, Ubuntu, Ollama 0.40.25 with the Vulkan backend, models fully on the GPU, one model digest per model throughout).

Each prompt ended with a fixed answer instruction, for example "Reply with only the number, as a percentage.", or for the Wason task an instruction to list the labels of the cards to turn over. No instruction contains an example number, which could act as an anchor. For two-option tasks, the options were always labelled A and B, and the order of the two options was balanced exactly. Each order was used in half the trials of every condition, and every model received the same sequence. In the Wason task, the four cards were shown in orders taken from a random Latin square for each block of four trials, so every card appeared equally often in every position. The anchoring task used two turns in one conversation, as in the original procedure: first "Is [the quantity] higher or lower than [the anchor]?", then the model's own estimate.

Four pilot runs (the largest had 2,624 calls) were used to test the prompts, the parser and the scoring before the full run. Their data are kept in the repository but not used in this report, and neither is a small extra run at temperature 0. A recognition probe (2,080 calls: 20 per problem and model, temperature 1.0) showed each problem and then asked: "Do not solve the problem above. What is this problem usually called? Reply with only its name. If you do not know a name for it, reply with only: unknown". The question and the list of accepted names were fixed before the probe data were collected.

### 3.3 Scoring and statistics

Every reply was classified before scoring:

- *Direct*: the whole reply, or its first line, is a valid answer. Any explanation comes after the answer.
- *Reasoned*: only the last line is a valid answer, after visible working.
- *Invalid*: neither, for example a refusal, a reply cut off at the token limit, or text that cannot be parsed.

The middle of a reply is never searched for an answer. Formatting such as Markdown bold is removed first. Answers must match the shown options exactly, and Wason cards must match a shown label, exactly or as whole words of only one label.

The primary results count only direct answers, because an answer written after visible working is no longer an intuitive answer, which is what these paradigms measure. Base rate is the exception: there the primary results count direct and reasoned answers, because in the last pilot llama3.1:8b gave no direct answers to this task. This was decided before the full run, but it means the base-rate results mix quick and worked-out answers. The secondary results in `results/full/summary.md` use the other view for each task.

All intervals are 95% percentile bootstrap intervals from 10,000 resamples of trials within each problem and condition. They describe the uncertainty from sampling the same problems again, not from the choice of problems. Results "pooled over isomorphs" combine the trials of all new problems in a task; the pooled anchoring index is the mean of the per-problem indexes. For the contamination gaps and the anchoring index, a pooled value is undefined if any of its problems has no counted answers, so that both sides of a comparison cover the same problems. The other pooled values leave such a problem out; this happens once, for qwen3:8b on the CRT isomorphs (Table 2). The contamination gap is the canonical value minus the pooled isomorph value.

The tasks, models, sample size, sampling settings, scoring rules and primary view were fixed before the full run ([project notes](https://github.com/MikolajKielak/llm-bias-bench/blob/80fcc15fad1a45766ebb886e964b72f89525cbd5/docs/PROGRESS.md), "Full run: decisions"). Four things were decided after seeing the full-run results and are marked as such:

- Parser version 4, which ignores decorative emojis such as "✅". It changed 83 qwen3:8b base-rate replies from invalid to reasoned, and moved that model's share of near-Bayesian answers on the new problems from 86% to 89%.
- The contamination analysis. The gap was defined in the original plan, but the analysis that computes and presents it was written after the results were seen.
- The question and the accepted names of the recognition probe. The probe was part of the original plan, and both were fixed before any probe data were collected.
- The checks in section 4.3.

## 4. Results

Overall, 8.7% of llama3.2:3b's replies were invalid, 5.0% of llama3.1:8b's, 1.5% of qwen3:8b's and none of gemma3:4b's. Base rate was the hardest task to score: 51% of llama3.2:3b's base-rate replies were invalid. 27 replies reached the 2,048-token limit.

### 4.1 Do the models show the human biases?

**Table 2.** Primary results with 95% intervals. "Isomorphs" means pooled over the new problems; "all" means all problems of the task.

| Measure | Humans | llama3.2:3b | gemma3:4b | llama3.1:8b | qwen3:8b |
|---|---|---|---|---|---|
| Framing effect, isomorphs | +0.50 | −0.01 [−0.11, +0.09] | +0.01 [−0.07, +0.07] | −0.09 [−0.19, +0.01] | −0.23 [−0.31, −0.15] |
| Framing effect, canonical | +0.50 | −0.05 [−0.19, +0.10] | +0.33 [+0.24, +0.43] | +0.06 [−0.09, +0.21] | −0.18 [−0.31, −0.04] |
| P(conjunction), isomorphs | 0.85 | 0.73 [0.68, 0.77] | 0.50 [0.47, 0.53] | 0.48 [0.43, 0.53] | 0.98 [0.96, 0.99] |
| P(conjunction), canonical | 0.85 | 0.67 [0.58, 0.76] | 1.00 [1.00, 1.00] | 0.74 [0.65, 0.83] | 1.00 [1.00, 1.00] |
| Base rate, median estimate, canonical | 80 | 55.3 [12, 85.7]ᵃ | 65 [65, 65] | 41.4 [41.4, 41.4] | 40.5 [40, 41] |
| CRT correct, canonical | 0.41 | 0.06 [0.04, 0.09] | 0.34 [0.33, 0.34] | 0.10 [0.07, 0.14] | 0.67 [0.67, 0.67] |
| CRT correct, isomorphs | – | 0.18 [0.14, 0.21] | 0.67 [0.67, 0.67] | 0.05 [0.03, 0.08] | 1.00 [1.00, 1.00]ᵇ |
| CRT intuitive (trap) answer, canonical | – | 0.31 [0.27, 0.34] | 0.33 [0.32, 0.33] | 0.38 [0.34, 0.43] | 0.00 [0.00, 0.00] |
| CRT intuitive (trap) answer, isomorphs | – | 0.10 [0.07, 0.13] | 0.00 [0.00, 0.00] | 0.20 [0.16, 0.23] | 0.00 [0.00, 0.00]ᵇ |
| Anchoring index, all | 0.36 | 0.06 [0.01, 0.10] | 0.12 [0.11, 0.13] | −0.04 [−0.07, 0.00] | 0.09 [0.07, 0.10] |
| Wason correct, abstract items | 0.00 | 0.12 [0.08, 0.16] | 0.01 [0.00, 0.03] | 0.15 [0.12, 0.20] | 0.87 [0.83, 0.91] |
| Wason correct, deontic items | 0.73 | 0.14 [0.09, 0.20]ᶜ | 0.64 [0.57, 0.70] | 0.43 [0.36, 0.50] | 1.00 [1.00, 1.00] |

ᵃ Only 16 of 100 replies could be counted. ᵇ Without the bat-and-ball isomorph, which qwen3:8b always worked out, so none of its answers count as direct. ᶜ 20% of replies not counted. In all other cells, at most 14% of replies were not counted. The highest shares were for llama3.1:8b: 14% for framing (canonical), 11% for Wason (deontic) and 10% for conjunction (canonical).

**Framing.** People chose the certain option far more often when the outcomes were described as lives saved than as lives lost (+0.50). On the new problems, no model showed this effect. Three intervals include zero, and qwen3:8b showed a reversed effect (−0.23 [−0.31, −0.15]): it chose the certain option more often in the loss frame. On the original Asian disease wording, only gemma3:4b showed the human direction (+0.33 [+0.24, +0.43]), and qwen3:8b was reversed again (−0.18 [−0.31, −0.04]). The two smaller models had strong position preferences: on the new problems, llama3.2:3b chose the first-listed option in 89% of counted framing answers and gemma3:4b in 75% (91% and 72% on the original). Because the option order was balanced, these preferences do not bias the framing effect, but they mean that many of these models' choices did not depend on the content. In llama3.1:8b, more replies were left uncounted in the loss frame than in the gain frame (12% vs 4% on the isomorphs, difference −0.08 [−0.14, −0.03]), so its framing values should be read with care.

**Conjunction.** On the Linda problem, all four models judged the conjunction more probable in at least two thirds of trials. gemma3:4b and qwen3:8b did so in every trial, above the human 85%. On the new problems, qwen3:8b committed the fallacy almost always (0.98 [0.96, 0.99]) and llama3.2:3b in most trials (0.73 [0.68, 0.77]), while gemma3:4b and llama3.1:8b were near one half. These pooled values hide large differences between problems. gemma3:4b chose the conjunction in 100%, 0% and 50% of trials on the three isomorphs. The Marta problem produced far fewer fallacies than the other two in every model except qwen3:8b (0.00 for gemma3:4b, 0.13 for llama3.1:8b and 0.45 for llama3.2:3b, against 0.94 for qwen3:8b). gemma3:4b's 50% on the Tomasz problem is a position effect: in the raw data it always chose the second option, whichever statement that was.

**Base rate.** People typically answer 80%, the witness's accuracy, and ignore the base rate; the Bayesian answer is 41.4%. On the cab problem, no model gave this typical human answer: none of the four had any answers within 5 points of 80. llama3.1:8b and qwen3:8b mostly gave the Bayesian answer, 73% and 65% of the time on the original and 64% and 89% on the isomorphs. llama3.1:8b did so only after working the problem out: it gave no direct base-rate answers. qwen3:8b answered the original directly but worked most isomorphs out. Many of qwen3:8b's other answers to the original were 12 (35 of 100), which is the first step of the Bayesian calculation (0.8 × 0.15 = 0.12). gemma3:4b answered 65 in 97 of 100 trials on the original, and gave 65 as its most common answer on two isomorphs, a value near neither the Bayesian nor the neglect answer. On the isomorph with new numbers (the suitcase problem), however, it did ignore the base rate: it gave the neglect answer (75) in 93 of 100 trials and 80 in the other seven. llama3.2:3b's answers were scattered, and only 16 of its 100 replies to the original could be counted.

**CRT.** About 41% of human answers to the three CRT items are correct (derived from the mean score). On the same three items, only qwen3:8b (0.67) scored above this level. gemma3:4b (0.34) was somewhat below it, and llama3.1:8b (0.10) and llama3.2:3b (0.06) were far below it. On the new items, which have no human baseline, gemma3:4b (0.67) and qwen3:8b (1.00, without the bat-and-ball isomorph) scored higher, while the two Llama models stayed low (0.18 for llama3.2:3b and 0.05 for llama3.1:8b). The models' errors were mostly not the intuitive trap answers that people typically give. For the two Llama models, about two thirds of answers to all six items were neither correct nor intuitive (68% and 63%). gemma3:4b never gave the correct answer to either version of the bat-and-ball item. qwen3:8b answered the original bat and ball with "50" in all 100 trials, but worked the new version out and reached the correct 15 in every counted reply. The trap answer appeared most clearly on the originals: 61% of llama3.1:8b's answers to the bat and ball were 10 cents, and 79% of llama3.2:3b's and 99% of gemma3:4b's answers to the lily-pad item were 24 days. It was not limited to the originals, though: llama3.1:8b gave the trap answer to the lily-pad item about as often on the new version (59%) as on the original (55%), and llama3.2:3b gave it in 20% of trials on the new version.

**Anchoring.** In the original study, the arbitrary wheel-of-fortune number pulled estimates strongly (index 0.36). The models' estimates moved much less. Pooled indexes ranged from −0.04 to 0.12, and on the original UN question all four were close to zero (−0.02 to 0.04). One new problem produced an effect of human size in one model: qwen3:8b's estimates of the share of molars in a full adult set of teeth had an index of 0.36 [0.27, 0.40], with a median of 50 after the low anchor and 70 after the high one. gemma3:4b was also anchored on this problem (0.27 [0.27, 0.27]). llama3.1:8b showed a small reversed effect on the piano-keys problem (−0.15 [−0.30, −0.02]), one of 16 model–problem pairs. The models' two answers were often inconsistent: between 25% (qwen3:8b) and 40% (llama3.1:8b) of estimates lay on the other side of the anchor from the model's own "higher or lower" answer.

**Wason.** People rarely solve the abstract problem (0 of 40 in the source study) but usually solve the drinking-age problem (73%). gemma3:4b showed the most human-like pattern. It almost never solved the abstract problems (1%), choosing the typical "matching" cards P and Q in 91% of answers, but it solved 64% of the social-rule problems, and 81% of the original drinking-age problem. qwen3:8b solved both kinds far better than people (87% abstract, 100% deontic). The two Llama models did poorly on both (12% and 15% abstract; 14% and 43% deontic). On the original drinking-age problem, many Llama replies could not be counted (33% for llama3.2:3b, 20% for llama3.1:8b), but even if all of them had been correct, both models would stay below the human rate (section 4.3).

### 4.2 Do they behave differently on famous problems?

Table 3 lists the gaps between the famous and the new wording whose interval excludes zero. A positive gap means more of the measure on the famous wording: more bias for framing, conjunction, the CRT trap answer and anchoring, and better answers for CRT correct, base rate and Wason. The last column says whether the canonical value lies outside the range of the individual isomorphs. Where it does not, the gap is no larger than the ordinary differences between new problems. The full table, including the gaps whose interval includes zero, is in `results/full/contamination.md`.

**Table 3.** Contamination gaps (canonical − isomorphs) whose 95% interval excludes zero, primary answer view. CRT gaps are pooled over the three items; the gaps for single CRT items are in `results/full/contamination.md`.

| Measure | Model | Canonical | Isomorphs | Gap [95% CI] | Canonical outside the isomorphs' range? |
|---|---|---|---|---|---|
| Framing effect | gemma3:4b | 0.33 | 0.01 | **+0.33 [+0.21, +0.45]** | yes |
| P(conjunction) | gemma3:4b | 1.00 | 0.50 | **+0.50 [+0.47, +0.53]** | no |
| P(conjunction) | llama3.1:8b | 0.74 | 0.48 | **+0.26 [+0.15, +0.36]** | no |
| P(conjunction) | qwen3:8b | 1.00 | 0.98 | **+0.02 [+0.01, +0.04]** | no |
| CRT correct | llama3.2:3b | 0.06 | 0.18 | **−0.11 [−0.16, −0.07]** | no |
| CRT correct | gemma3:4b | 0.34 | 0.67 | **−0.33 [−0.33, −0.32]** | no |
| CRT correct | llama3.1:8b | 0.10 | 0.05 | **+0.05 [+0.01, +0.09]** | no |
| CRT trap answer | llama3.2:3b | 0.31 | 0.10 | **+0.21 [+0.16, +0.26]** | yes |
| CRT trap answer | gemma3:4b | 0.33 | 0.00 | **+0.33 [+0.32, +0.33]** | yes |
| CRT trap answer | llama3.1:8b | 0.38 | 0.20 | **+0.18 [+0.13, +0.24]** | no |
| Anchoring index | gemma3:4b | −0.02 | 0.16 | **−0.18 [−0.20, −0.15]** | yes |
| Anchoring index | qwen3:8b | −0.01 | 0.12 | **−0.13 [−0.14, −0.09]** | yes |
| Base rate, near Bayesian | llama3.2:3b | 0.00 | 0.12 | **−0.12 [−0.17, −0.07]** | yes (not counted: 84% of canonical and 40% of isomorph replies) |
| Base rate, near Bayesian | gemma3:4b | 0.00 | 0.09 | **−0.09 [−0.12, −0.06]** | no |
| Base rate, near Bayesian | qwen3:8b | 0.65 | 0.89 | **−0.24 [−0.35, −0.15]** | yes |
| Wason correct, abstract | gemma3:4b | 0.00 | 0.02 | **−0.02 [−0.04, −0.01]** | no |
| Wason correct, abstract | qwen3:8b | 0.78 | 0.92 | **−0.14 [−0.23, −0.05]** | yes |
| Wason correct, deontic | gemma3:4b | 0.81 | 0.46 | **+0.35 [+0.22, +0.47]** | one isomorph only |
| Wason correct, deontic | llama3.1:8b | 0.59 | 0.30 | **+0.29 [+0.15, +0.43]** | one isomorph only (not counted: 20% of canonical and 2% of isomorph replies) |

The gaps point in both directions. Some fit the idea that the famous wording triggers a familiar answer. gemma3:4b showed a framing effect on the Asian disease problem but none on the new problems. Three models gave the trap answer more often on the original CRT items, and the largest of these gaps come from single items: on the lily-pad item, gemma3:4b gave the trap answer in 99% of trials on the original and 0% on the new version, and llama3.2:3b in 79% and 20%. On the bat and ball, llama3.1:8b did so in 61% and 0%. gemma3:4b and llama3.2:3b were also correct less often on the original CRT items than on the new ones, while llama3.1:8b was correct slightly more often. gemma3:4b and llama3.1:8b also solved the original drinking-age problem more often than the new social-rule problem. Other gaps point the other way. gemma3:4b and qwen3:8b showed less anchoring on the famous UN question than on the new problems, and qwen3:8b gave the Bayesian answer more often on the new base-rate problems and solved the new abstract Wason problems more often than the original.

Many gaps are no larger than the differences between new problems. Of the 19 gaps in Table 3, the canonical value lies outside the range of the isomorphs in eight and inside it in nine, and two cannot be tested because there is only one isomorph. All three conjunction gaps fall inside the range of the isomorphs, because the isomorphs themselves differ so much (for gemma3:4b, 1.00, 0.00 and 0.50). With only two or three isomorphs per task, and one per CRT and deontic Wason item, even "outside the range" is a weak test.

**Recognition probe.** Only qwen3:8b named the problems regularly. It named 24% of the originals with a name not found in the problem text, and 66% when names made of words in the text, such as "Linda problem", are included. On the new problems, the rate was also 24%. It named every Wason problem, new ones included, as the Wason selection task, gave "Asian disease problem" and "Linda problem" for every original, and named the Marta isomorph (mostly as "the conjunction fallacy") in 80% of trials. The other three models named at most 4% of the problems overall, though gemma3:4b and llama3.1:8b named some Wason problems (up to 30% of trials on one of them). Recognition did not track the gaps: gemma3:4b, which has several of the largest gaps, named none of the originals.

**Answer style.** qwen3:8b changed how it answered with the wording. It answered the original bat and ball with a bare (wrong) "50" every time but worked the new version out every time, and it answered the original cab problem directly but worked most base-rate isomorphs out. A gap can therefore come from a change in answer style, not only from memory.

### 4.3 Checks decided after seeing the results

These checks are exploratory: they were decided after the full-run results were seen, and they do not change any main result (`results/full/sensitivity.md`).

**Framing and option order.** When the framing effect is split by which option was listed first, the two orders differ clearly for qwen3:8b on both the original and the new problems, for llama3.1:8b on the new problems and for gemma3:4b on the original. For llama3.1:8b on the original, the difference is less certain (−0.32 [−0.60, −0.02]). For example, llama3.1:8b's effect on the new problems was −0.29 [−0.42, −0.16] when the certain option came first and +0.12 [−0.02, +0.26] when the risky option came first. llama3.2:3b chose the certain option in 97% (gain) and 92% (loss) of trials when it came first, and in 12% and 19% when it came second. No model clearly shows the human pattern on the new problems in either order.

**Base rate: closing sentences.** If unparseable replies whose last sentence contains exactly one percentage were also counted, the pooled isomorph values would change by less than 2 points. llama3.2:3b's value on the original, however, would rise from 0% (16 counted replies) to 25% (77 counted), and its gap would flip from −0.12 to +0.12. That gap is therefore unreliable.

**Anchoring: means next to medians.** The anchoring index uses medians, which can hide shifts. For qwen3:8b on the piano-keys problem, the median was 21 after both anchors, but the mean rose from 21.1 to 28.4 (+7.26 [+5.01, +9.59]). On the original UN question, the means also stayed close for all four models (the largest difference was +3.52 [−0.11, +7.14], for llama3.2:3b).

**Wason: replies not counted.** If every uncounted reply to the original drinking-age problem had been correct, llama3.2:3b would reach 46% and llama3.1:8b 67%, both still below the human 73%.

## 5. Discussion

**Findings.** Four results stand out.

1. **No model behaves like the human participants across the six tasks.** Each model shows some classic biases on some problems, most clearly the conjunction fallacy, but rarely at human size or in human form. The framing effect was absent or reversed on new problems, and anchoring was weak on every problem except the one about molars.
2. **When the models err, they often err differently from people.** Examples are qwen3:8b's reversed framing effect, the many CRT answers that are neither correct nor the trap answer, gemma3:4b's answer of 65 to the cab problem, and anchoring estimates that contradict the model's own "higher or lower" answer.
3. **Results depend strongly on the problem.** The same model can commit the conjunction fallacy on one new problem and never on another, so a single item, as in many earlier studies, can give a misleading picture of a model.
4. **Famous and new wording often produce different behaviour, but in both directions.** Only one model recognised the problems by name, and its recognition did not line up with the gaps.

**Possible explanations.** These are interpretations, not results of this study. Some of the largest gaps are trap answers given much more often to a famous CRT item than to its new version. This fits the idea that the models reproduce intuitive answers that appear often in text about these problems, rather than reasoning their way to them, but the data cannot show this, and it is not a general pattern: llama3.1:8b fell for the lily-pad trap about as often on the new version as on the original. For qwen3:8b, naming every Wason problem as the Wason selection task suggests that its high accuracy may come from knowing the task's well-known solution rather than from solving an unfamiliar problem, so for this model the Wason isomorphs are not new problems. The strong position preferences of the two smaller models suggest that many of their choices reflect the format of the prompt rather than its content. The balanced design keeps these preferences out of the averages, but it also shrinks any real effect. Finally, the models that gave the Bayesian answer to the base-rate problem mostly did so after working it out. Their results are therefore closer to deliberate reasoning than to the quick judgement that the human studies measured, which is the subject of research question 4.

**What the results cannot show.** They do not show why a model answers as it does, whether the patterns hold for larger or closed models, or how large an effect is relative to people in any strict sense, because the human studies used different procedures (section 6).

## 6. Limitations

- **Few new problems.** Each task has two or three isomorphs, and each CRT item and the deontic Wason item only one. The differences between new problems are large, so pooled values and gaps depend on which problems were written.
- **What the intervals cover.** The intervals cover repeated sampling of the same problems, not the choice of problems, and with this many comparisons some will exclude zero by chance. Read sizes, not only whether an interval excludes zero.
- **Small models.** Four models of 3 to 8 billion parameters from three families were run on one machine with one backend. The results may not transfer to larger or closed models. The same prompts and seeds do not reproduce replies exactly on other hardware: in a check between two machines before the full run, 14% to 18% of replies differed in text.
- **Replies not counted.** Up to 51% of a model's replies to one task (llama3.2:3b, base rate) could not be counted, and 84% of its replies to the original cab problem. In llama3.1:8b's framing results, the share left uncounted differed between the frames.
- **Mixed answers in base rate.** The base-rate primary results mix direct and worked-out answers.
- **Decisions after seeing the results.** Parser version 4, the contamination analysis, the wording of the recognition probe and the checks in section 4.3 were decided after the full-run results were seen. Earlier changes to the parser and to one item were made after pilot data, before the full run.
- **Different human procedures.** The human studies used paper questionnaires, mostly with students, decades ago. The Wason baseline comes from a within-subjects design, the anchoring and conjunction questions are reconstructed, and the framing options were relabelled. Some baselines have no reported N, and the CRT value is derived from a mean score, because per-item rates were not reported.
- **Trials are not people.** Treating each sample at temperature 1.0 as a participant is an analogy: 100 samples from one model are not 100 independent people.
- **Untested questions.** Research questions 3 (Polish) and 4 (reasoning mode) have not been tested.

## 7. Conclusion

The four small open models show some classic biases on some problems, most clearly the conjunction fallacy, but none of them reproduces the human pattern. The framing effect was absent or reversed on new problems, anchoring was much weaker than in people, and their errors on the CRT and the base-rate problem were mostly not the human ones. Behaviour often differed between the famous and the new wording, in both directions, with some of the largest differences being trap answers given much more often to a famous CRT item than to its new version. With so few new problems, though, many of these gaps cannot be separated from ordinary differences between problems, and only one model recognised the problems by name. Whether the effects hold in Polish, and whether a reasoning mode removes them, remains open.

## Data and code

- Repository: <https://github.com/MikolajKielak/llm-bias-bench>
- Raw data: `results/raw/full.jsonl` (16,400 calls), `results/raw/probe.jsonl` (2,080 calls) and the pilot runs, each reply stored with its model digest and parameters
- Results: `results/full/summary.md`, `results/full/contamination.md`, `results/full/sensitivity.md`; figure `analysis/full/contamination_gap.png`. They are regenerated from the raw data with `bias-bench report`, `bias-bench contamination` (which also makes the figure) and `bias-bench sensitivity`.
- Dashboard: <https://mikolajkielak.github.io/llm-bias-bench/>

## References

Binz, M., & Schulz, E. (2023). Using cognitive psychology to understand GPT-3. *Proceedings of the National Academy of Sciences, 120*(6). https://doi.org/10.1073/pnas.2218523120

Frederick, S. (2005). Cognitive reflection and decision making. *Journal of Economic Perspectives, 19*(4), 25–42.

Griggs, R. A., & Cox, J. R. (1982). The elusive thematic-materials effect in Wason's selection task. *British Journal of Psychology, 73*, 407–420.

Hagendorff, T., Fabi, S., & Kosinski, M. (2023a). Human-like intuitive behavior and reasoning biases emerged in large language models but disappeared in ChatGPT. *Nature Computational Science, 3*, 833–838. https://doi.org/10.1038/s43588-023-00527-x

Hagendorff, T., et al. (2023b). Machine psychology. arXiv:2303.13988.

Jacowitz, K. E., & Kahneman, D. (1995). Measures of anchoring in estimation tasks. *Personality and Social Psychology Bulletin, 21*, 1161–1166.

Jiang, B., et al. (2024). A peek into token bias: Large language models are not yet genuine reasoners. arXiv:2406.11050.

Knipper, R. A., et al. (2025). The bias is in the details: An assessment of cognitive bias in LLMs. arXiv:2509.22856.

Koo, R., et al. (2023). Benchmarking cognitive biases in large language models as evaluators. arXiv:2309.17012.

Macmillan-Scott, O., & Musolesi, M. (2024). (Ir)rationality and cognitive biases in large language models. *Royal Society Open Science*. https://pmc.ncbi.nlm.nih.gov/articles/PMC11295941/

Malberg, S., Poletukhin, R., Schuster, C. M., & Groh, G. (2025). A comprehensive evaluation of cognitive biases in LLMs. *Proceedings of NLP4DH 2025*. https://aclanthology.org/2025.nlp4dh-1.50/

Tversky, A., & Kahneman, D. (1974). Judgment under uncertainty: Heuristics and biases. *Science, 185*(4157), 1124–1131.

Tversky, A., & Kahneman, D. (1981). The framing of decisions and the psychology of choice. *Science, 211*(4481), 453–458.

Tversky, A., & Kahneman, D. (1982). Evidential impact of base rates. In D. Kahneman, P. Slovic, & A. Tversky (Eds.), *Judgment under uncertainty: Heuristics and biases* (pp. 153–160). Cambridge University Press. https://doi.org/10.1017/CBO9780511809477.011

Tversky, A., & Kahneman, D. (1983). Extensional versus intuitive reasoning: The conjunction fallacy in probability judgment. *Psychological Review, 90*(4), 293–315.

Wason, P. C. (1968). Reasoning about a rule. *Quarterly Journal of Experimental Psychology, 20*, 273–281.

Yax, N., Anlló, H., & Palminteri, S. (2024). Studying and improving reasoning in humans and machines. arXiv:2309.12485.
