# Do LLMs think like humans?

*Mikołaj Kielak*

> Notes in boxes like this one are reminders. Delete each one when its section is written.

## Summary

> Write this last. In 4–5 sentences: the question, what you did, the main result, and the most important limitation.

## 1. Introduction

> Why does it matter whether language models show human biases? Then your research questions.
> Questions 1 (replication) and 2 (famous vs new problems) are tested. Questions 3 (Polish) and 4 (reasoning mode) are not: say so here.
> Source: `docs/SPEC.md`.

## 2. Related work

> What did earlier studies find, and how is yours different? Source: `docs/RELATED_WORK.md`.

## 3. Method

### 3.1 Tasks and human baselines

> The six tasks, the original study for each, and how the new problems were made and by whom.
> Sources: `tasks/`, `baselines/human.yaml`.

### 3.2 Models and procedure

> Four models, run locally. 100 trials per problem and condition, each in a fresh conversation. Temperature, and how option order was balanced.
> Sources: `configs/full.yaml`, `docs/PROGRESS.md` ("Full run: decisions").

### 3.3 Scoring and statistics

> How replies were read, and which answers count. Base rate is the exception: worked-out answers count there too.
> What the confidence intervals cover. What was decided before the full run, and what after.

## 4. Results

> For every number: the model, the 95% interval, and the share of replies not counted if it is large.
> Sources: the dashboard and `results/full/summary.md`.

### 4.1 Do the models show the human biases?

> Compare with the human values, task by task or only the clearest cases.

### 4.2 Do they behave differently on famous problems?

> The contamination gap and the recognition probe. Source: `results/full/contamination.md`.

### 4.3 Checks decided after seeing the results

> For example, option order in framing. Label these as exploratory. Source: `results/full/sensitivity.md`.

## 5. Discussion

> What do the results mean together? What can they not show? Keep findings and explanations apart.

## 6. Limitations

> Consider: few new problems per task, intervals that cover trials but not the choice of problems, four small models, replies not counted, changes made after seeing the results, and human studies with a different procedure.

## 7. Conclusion

> Two or three sentences that answer your research questions.

## Data and code

> Links to the repository, the raw data and the dashboard. How AI was used: see the README.

## References

> Every study you cite. Most are already in `docs/RELATED_WORK.md`.
