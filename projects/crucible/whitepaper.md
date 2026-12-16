# Crucible: What Identical Prompts Showed About Prompt Evolution

**Jeffrey Sidebottom · December 2026 · Retrospective analysis of records from March 14 to April 1, 2026**

[Case study](README.md) · [Methodology](methodology.md) · [Experiment](experiment.md) · [Evidence](evidence/README.md)

## Summary

Crucible was a personal project that tried to improve AI agents by changing their written instructions, scoring the results, and keeping changes that passed a promotion rule. Its logs hold 1,597 scored runs across 11 agents. Five changed prompts were promoted.

A bug made those logs unusually informative. The step meant to combine two prompts often returned an exact copy of one it already had. The system then scored identical text as if it were a new candidate. Those copies show how much scores moved when nothing had changed.

The main findings:

- **Identical prompts often scored differently enough to matter.** In 12 of 24 same-cycle pairs, the gap was larger than 0.02, the minimum gain a specialist needed for promotion.
- **Three of the five promoted prompts had an identical twin that failed in the same cycle.** Two of those twins scored below the baseline.
- **Changed prompts showed no average gain.** Across 105 comparisons, the mean difference from the baseline was -0.0001.
- **Missing data was scored as if it were real.** In four cycles the models returned almost nothing, and every run still scored at least 0.425.

These records do not show that Crucible made agents more capable. They do show why an evaluation system needs to be tested on identical inputs before its decisions are trusted.

## What was built

Crucible changed an agent's instruction file and left the model itself alone. One cycle worked like this:

1. Score the current prompt on a set of tasks. This is the baseline.
2. Generate candidates. Most rewrite one section of the prompt. A *crossover* candidate combines sections from two others.
3. Score the candidates and compare them with the baseline.
4. Promote the best candidate that passes the rule, or keep the baseline.

The work had two phases:

| | Phase 1 | Phase 2 |
|---|---|---|
| Dates, 2026 | March 14 to 27 | March 30 to April 1 |
| Agents | A director and 10 specialists | Backend specialist |
| Baseline | Scored again in each cycle | Stored from an earlier calibration |
| Cycles with logged runs | 54 (45 completed) | 7 (6 completed) |
| Logged runs | 1,524 | 73 |
| Promotions | 5 | 0 |

### How a run was scored

Each run received an acceptance score, the fraction of automated checks it passed, and a quality score from a model acting as judge. These were combined with efficiency and completion credit into a single number called fitness.

If the judge's response was empty or could not be read, quality defaulted to 0.5. In the later version, the judge was skipped and quality set to 0 when acceptance was below 0.3.

The formula changed during the project. The first version added every term regardless of acceptance. The version in the March 28 source limited the credit a weak run could earn:

| Acceptance | Fitness for a specialist, March 28 version |
|---|---|
| 0 | One quarter of the weighted quality score, capped at 0.10 |
| Above 0 and below 0.5 | 0.20 × acceptance + 0.40 × quality |
| 0.5 or higher | Full formula, adding efficiency and completion credit |

### How a candidate was promoted

The promotion rule also changed:

- **Until March 23:** the candidate's mean fitness had to beat the baseline by more than 0.02, or 0.05 for the director. There was no significance test. All five promotions were decided this way on March 14 and 15.
- **From March 23:** the candidate also needed p below 0.05 on a one-sided Welch t-test. No candidate was promoted after this change.

## How this review was done

In December 2026 I combined the logs from both phases into one [published extract](evidence/run-log.json). No models were run.

Each candidate's ID contains the start of the SHA-256 hash of its prompt, so two candidates with the same hash have the same text. The hashes match the text in every prompt file that was preserved. Many phase 1 prompt files were not preserved, and for those the ID is the evidence.

I compared arms only when they ran the same tasks the same number of times, with at least five runs each. I left out 12 cycles, 326 runs in total, where all arms or all but one had identical scores. At least four of those were outages, described below.

## Results across the full log

### Most crossovers were copies

Of 53 crossover candidates, 28 were copies of a parent and 10 were copies of the baseline. Only 15 contained new text. The copies used 250 runs.

The cause is in the code. The crossover step picked two sections at random, took those from one parent, and took the rest from the other. It did not check which sections had been edited. With six sections and one edit in each parent, only 4 of the 15 possible picks combine both edits.

I tested this on the [featured experiment](experiment.md). Running the preserved crossover function on its two parents with the recorded picks returns the baseline exactly.

### Identical prompts scored differently

The copies make it possible to compare identical text within the same cycle. There are 24 such pairs in phase 1.

| Same-cycle comparison | Pairs | Typical gap (RMS) | Gap above 0.02 |
|---|---:|---:|---:|
| Identical text | 24 | 0.0255 | 12 |
| Changed prompt vs baseline | 105 | 0.0357 | 41 |

RMS is the root mean square, a measure of typical size that ignores direction. The gaps between identical prompts ranged from -0.0472 to +0.0607.

Changed prompts did vary more overall. That could reflect real effects in both directions, or noisier tasks later in the phase. On March 14 and 15, when every promotion was made, identical prompts differed slightly more (0.0278, 17 pairs) than changed prompts differed from their baselines (0.0218, 62 comparisons).

The average gain for changed prompts was -0.0001. One of the 105 comparisons passes the later gate. If no change had any effect, a 5% test would be expected to pass a few by chance.

### The five promotions do not hold up well

![Gain over baseline for the five promoted prompts. The director, frontend and security prompts each had an identical twin that missed the promotion threshold.](assets/promotion-twins.svg)

| Agent | Gain when promoted | p | Gain of identical twin |
|---|---:|---:|---:|
| Research | +0.0443 | 0.1614 | No twin |
| Director | +0.0899 | 0.0464 | +0.0292 |
| Frontend | +0.0230 | 0.1568 | -0.0229 |
| ML | +0.0283 | 0.0895 | No twin |
| Security | +0.0233 | 0.1078 | -0.0088 |

The p-values come from applying the later test to the original scores. Only the director's promotion would have passed.

The director's twin gained 0.0292, short of its 0.05 threshold. When the promoted text served as the baseline in the next cycle, on the same tasks, it averaged 0.8283. The prompt it replaced had averaged 0.8348.

The research prompt held up better. In the next cycle it averaged 0.8455 as the baseline and 0.8200 as an accidental copy. Both are above the 0.7993 of the prompt it replaced, though the original difference was not significant. The other three have no later run on the same set of tasks.

### Outages were scored as results

In four cycles on March 23, neither the agent nor the judge returned more than 8 output tokens on any run. All 184 runs were still scored, between 0.425 and 0.525, and all four cycles were recorded as complete.

A run that produced nothing could earn 0.425. The early formula gave it 0.25 in efficiency credit for using few resources, plus 0.175 from the default quality score of 0.5. Because every arm failed in the same way, no candidate gained and nothing was promoted.

## A closer look at one experiment

The best-preserved cycle ran on March 30, with the backend agent on Claude Haiku 4.5. It has full prompts as well as scores. Two tasks are represented: a middleware pipeline and an event-sourced ledger. The stored baseline was scored on March 29.

| Prompt | What changed | Middleware records | Ledger records |
|---|---|---:|---:|
| Stored baseline | Nothing | 2 | 2 |
| Exploit | Added rules aimed at the observed weakness | 4 | 4 |
| Contrast | Added workflow-ordering rules | 4 | 0 |
| Labeled crossover | Nothing: identical to baseline | 4 | 4 |

This section calls the crossover-labeled prompt the *unchanged prompt*. I applied the later gate to these records to show how it behaves. This does not reconstruct the decision made at the time, when the cycle recorded no winner.

![Recorded fitness scores for each prompt on the ledger and middleware tasks. Both ledger baseline scores used the default judge value.](assets/placebo-check.svg)

### The unchanged prompt passed the gate

| Comparison, ledger task | Gain | p | Passes |
|---|---:|---:|---|
| Unchanged prompt vs stored baseline | +0.0973 | 0.0103 | Yes |
| Exploit vs stored baseline | +0.1061 | 0.0133 | Yes |
| Exploit vs unchanged prompt, same cycle | +0.0088 | 0.1903 | No |

The first row is a false positive, since the two prompts are the same text. The second row looks like a success until it is read beside the first. Nearly all of the exploit's gain also appeared with no change at all.

Pooling both tasks gives a similar picture for the exploit and a different one for the unchanged prompt:

| Comparison, both tasks pooled | Gain | p | Passes |
|---|---:|---:|---|
| Unchanged prompt vs stored baseline | +0.1387 | 0.0994 | No |
| Exploit vs stored baseline | +0.2031 | 0.0361 | Yes |
| Exploit vs unchanged prompt, same cycle | +0.0644 | 0.1732 | No |

On the middleware task alone, none of these three comparisons passes.

### Most of the ledger gain came from missing judge scores

The [calibration record](evidence/baseline-judge-fields.json) explains much of the false positive. Both ledger baseline runs have a quality score of exactly 0.5 with no strengths, weaknesses or dimension scores from the judge. That matches the default for a missing or unreadable response. The same pattern appears in 4 of the 20 runs in that calibration.

All ledger scores fall in the middle band of the formula, so fitness can be split into its two parts:

| Ledger task | Mean acceptance | Mean quality | Mean fitness |
|---|---:|---:|---:|
| Stored baseline | 0.3889 | 0.5000 (default) | 0.2778 |
| Unchanged prompt | 0.4444 | 0.7157 (inferred) | 0.3751 |
| Exploit | 0.4444 | 0.7375 (inferred) | 0.3839 |

Candidate quality scores were not preserved, so they are inferred by solving the formula for quality. On that basis, 0.0862 of the unchanged prompt's 0.0973 gain, or 89%, comes from the quality term. The baseline was held at a default while the candidates appear to have received real judge scores.

Using acceptance alone, neither the unchanged prompt nor the exploit passes against the stored baseline (p = 0.25 for both). All eight ledger candidate runs have the same acceptance score, 0.4444.

### The middleware scores varied too much to resolve small gains

The same baseline text produced six middleware scores, two in calibration and four as the unchanged prompt. They ranged from 0.05 to 0.585, with a standard deviation of 0.2438. Missing judge scores do not explain this spread.

The scoring rules do explain part of it. Both 0.05 scores had acceptance of 0.25. That is below the 0.3 cutoff, so quality counted as 0. The skipped judge is recorded for the baseline run and inferred for the candidate run. A small change in checks passed could therefore cause a large change in fitness.

With that much variation, small gains need many runs to detect:

| True gain in fitness | Runs needed per prompt |
|---:|---:|
| 0.02 (the gate's minimum) | about 1,840 |
| 0.05 | 295 |
| 0.10 | 74 |
| 0.20 | 19 |

These are approximations for 80% power with a one-sided 5% test. They rest on a standard deviation estimated from only six scores. The experiment had two to four records per prompt on each task.

## What the records do not show

- **No capability gain.** Nothing here establishes that any evolved prompt was better, on these tasks or on others.
- **No proof that every change was useless.** The data cannot separate small effects from noise. The research prompt may have helped.
- **Independence is not confirmed.** Runs are logged events. Some comparisons also share a baseline, so the 105 comparisons are not independent of each other.
- **Phase 1 conditions changed.** Scoring, tasks and the promotion rule were revised during the phase. Specialists ran mostly on Claude Sonnet 4.6, the ML agent on Claude Haiku 4.5, and the director on Claude Opus 4.6.
- **The history is incomplete.** The scored log begins on March 14. Two prompt backups from March 13 suggest earlier promotions, and no scores for them were found. Some phase 1 cycles survive only as log entries.
- **The small experiment is very small.** With samples of four and two, an exact permutation test cannot produce a one-sided p below 1 in 15, about 0.067. The p-values there depend on t-test assumptions that the data cannot check.
- **Some causes are unknown.** The records do not say why judge output was missing on March 29. On the middleware task, the unchanged prompt averaged 0.4175 on March 30 against 0.2375 the day before. Chance could account for that, and so could a change in conditions.

One label was changed for publication. The coordinating agent is called the director in the extract and in this paper. Its original name still appears in the preserved prompt files. No score was altered.

## Why the work stopped

There were several reasons:

- **Cost and time.** Breeding cycles used more than I could sustain on a personal project, and the benchmarks and baseline formulas still needed substantial work.
- **A test that did not fit later benchmarks.** The project moved toward SWE-bench tasks with pass-or-fail outcomes and single runs. The promotion gate was built for continuous scores with repeated runs.
- **No holdout check.** A check on tasks kept out of the search was part of the plan and was never implemented. Without one, a prompt could be fitted to the benchmark and still be promoted.

The findings in this paper came from the later review. They were not the reason the work stopped.

## What I would do differently

Crucible already did one important thing in phase 1: it scored a fresh baseline in every cycle. Phase 2 dropped that to save runs. The rest of this list is proposed and has not been tested.

1. **Run identical prompts against each other first.** If the rule promotes a copy, it is not ready to judge a change.
2. **Keep scoring the baseline in the same cycle.** A stored baseline with missing judge scores distorts every comparison made against it.
3. **Treat missing output as missing.** Stop the cycle or rerun the job. A default value should never enter a comparison.
4. **Check every final prompt by hash.** Reject copies of the baseline or of another candidate, unless the copy is there on purpose.
5. **Set the minimum gain from measured noise.** A threshold of 0.02 was smaller than the typical gap between identical prompts.
6. **Retest before promoting.** Score the winner again on fresh runs, and on tasks that played no part in creating or selecting it.
7. **Report acceptance separately.** A combined score can hide that the functional result did not change.

## My role

I originated the idea and was responsible for the mutation plan, the promotion criteria, and the interpretation of results. The code was written with LLM assistance under my direction.

## Reproduce the numbers

From the repository root, with Python 3.9 or later and no other dependencies:

```sh
python3 -B projects/crucible/src/history_analysis.py
python3 -B projects/crucible/src/noise_analysis.py
python3 -B -m unittest discover -s projects/crucible/tests -v
```

The first command covers the full log and the second covers the single experiment. The tests check the main figures and the prompt hashes. None of them calls a model.
