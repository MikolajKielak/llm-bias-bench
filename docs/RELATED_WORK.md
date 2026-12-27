# Related work: reading list

Read these before you write the report. At minimum, read the abstract, the method section and the main figure of each. Add one line to each entry saying what you took from it.

## LLMs on cognitive-psychology tasks

- **Binz & Schulz (2023).** *Using cognitive psychology to understand GPT-3.* PNAS 120(6). https://doi.org/10.1073/pnas.2218523120
  GPT-3 was tested on classic vignettes (including Linda) and on decision, exploration and causal-reasoning tasks. The paper reports that small perturbations to the vignettes can lead the model astray, which motivates our isomorph variants.
- **Hagendorff, Fabi & Kosinski (2023).** *Human-like intuitive behavior and reasoning biases emerged in large language models but disappeared in ChatGPT.* Nature Computational Science 3, 833–838. https://doi.org/10.1038/s43588-023-00527-x
  CRT and semantic illusions across the GPT family. Larger models showed more human-like intuitive errors until ChatGPT and GPT-4, which mostly avoided them. This is the closest paper to our CRT task and to RQ4.
- **Yax, Anlló & Palminteri (2024).** *Studying and improving reasoning in humans and machines.* arXiv:2309.12485 / PMC11332180.
  New variants of CRT and Linda-style problems to control for contamination, given to both humans and models. Models and humans responded differently to prompting strategies.
- **Macmillan-Scott & Musolesi (2024).** *(Ir)rationality and cognitive biases in large language models.* Royal Society Open Science. https://pmc.ncbi.nlm.nih.gov/articles/PMC11295941/
  Seven models on cognitive-psychology tasks. Like humans, they answered irrationally, but their errors were not always human-like.

## Large-scale bias benchmarks

- **Malberg, Poletukhin, Schuster & Groh (2025).** *A Comprehensive Evaluation of Cognitive Biases in LLMs.* NLP4DH 2025. https://aclanthology.org/2025.nlp4dh-1.50/ (code: github.com/simonmalberg/cognitive-biases-in-llms)
  30 biases, 20 models, a 30,000-test dataset of managerial decision scenarios. It found evidence of every bias in at least some models. This is the "big benchmark" we deliberately don't compete with.
- **Knipper et al. (2025).** *The Bias is in the Details: An Assessment of Cognitive Bias in LLMs.* arXiv:2509.22856.
  8 biases, 45 models, about 2.8 million responses. Model size and how specific the prompt is both affect susceptibility.
- **Koo et al. (2023).** *Benchmarking Cognitive Biases in Large Language Models as Evaluators.* arXiv:2309.17012.
  A different angle: the biases of LLMs used as judges of other text.

## Contamination and "token bias"

- **Jiang et al. (2024).** *A Peek into Token Bias: Large Language Models Are Not Yet Genuine Reasoners.* arXiv:2406.11050.
  Changing surface tokens such as names in Linda-style problems shifts model answers, which suggests pattern matching on famous problems. This is the core motivation for RQ2. Their matched-pairs test is worth copying.
- **Hagendorff et al. (2023–).** *Machine Psychology.* arXiv:2303.13988.
  A methods guide. It warns that most studies don't control for training-data contamination and recommends new or procedurally generated items.

## Original human studies (needed for baselines; cite page/table)

- Tversky & Kahneman (1974). Judgment under uncertainty: heuristics and biases. *Science* 185, 1124–1131.
- Tversky & Kahneman (1981). The framing of decisions and the psychology of choice. *Science* 211, 453–458.
- Tversky & Kahneman (1983). Extensional versus intuitive reasoning: the conjunction fallacy. *Psychological Review* 90, 293–315.
- Frederick (2005). Cognitive reflection and decision making. *Journal of Economic Perspectives* 19(4), 25–42.
- Jacowitz & Kahneman (1995). Measures of anchoring in estimation tasks. *Personality and Social Psychology Bulletin* 21, 1161–1166.
- Bar-Hillel (1980). The base-rate fallacy in probability judgments. *Acta Psychologica* 44, 211–233.
- Wason (1968). Reasoning about a rule. *Quarterly Journal of Experimental Psychology* 20, 273–281.
- Griggs & Cox (1982). The elusive thematic-materials effect in Wason's selection task. *British Journal of Psychology* 73, 407–420.

## How this project differs (write this paragraph yourself after reading)

## How this project differs

Large benchmarks such as Malberg et al. (2025) and Knipper et al. (2025)
cover many biases across many models, mostly with scenarios written for the
benchmark. On the other hand, this project goes the other way: six classic paradigms studied in
depth, each tied to the original human study through a page-cited baseline,
so model results can be read directly against the human data. Following the
warning in Machine Psychology (Hagendorff et al.) and the token-bias results
of Jiang et al. (2024), every task pairs the canonical textbook wording with
structurally identical new items, from near variants that change only surface
details to far variants with a new setting. That way the gap between famous
and new problems is measured rather than assumed. Unlike much earlier work on
closed API models (Binz & Schulz, 2023; Hagendorff, Fabi & Kosinski, 2023),
it uses open models run locally, and every raw response is logged with its
model digest and sampling parameters, so every number can be regenerated from
the logs. Two choices matter for reading the results. First, answers are
classified by whether they came before or after visible reasoning, and only
answers given before any reasoning count towards the primary metrics. Second,
the rules for revising items and handling problem cases were fixed before the
main run, and checks decided after seeing the results are reported
separately.
