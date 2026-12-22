# Success metrics: is the review room doing its job?

*Made by `python3 review/make_metrics.py` from `review/room.sql`, the same SQL the demo runs. Sample data: the model's answers, the AI judge's grades and people's grades are simulated (see the README, Limits). The targets were written into `data/metric_targets.csv` before v2 was built.*

The release gates (G1 to G10 in the README) say whether a version of the help desk bot should ship. This page is about the room that makes that call. A review room earns its keep if it makes the right call, makes it without burning a week of people's time, and never waves through the kind of miss a customer would screenshot.

## The one number

**People-hours to reach a release call.** v1 needs 3.13 hours of two reviewers' time for every release (47 answers, 2 people, 2 minutes each). The AI judge costs cents; people are about 99% of what a review costs, and the reviewer rota is what a release actually waits for. So this is the number that says whether the room is getting better at its job.

It is only worth lowering if the calls stay right. That is what the guardrails are for: if spot checks ever change a call, or wave through a hard-rule miss, the hours saved don't count.

## Scorecard

| | Metric | v1 | v2 | Target | Result |
|---|---|---|---|---|---|
| Main outcome | **M1** People-hours to reach a release call (newest release) | 3.13 h (47 answers × 2 people) | 2.07 h (31 answers × 2 people) | at most 1.57 h | **Not met** |
| Supporting | **S1** Automated grade vs people: kappa on the newest release | 0.11 (all releases: 0.17) | 0.65 (all releases: 0.86) | at least 0.60 | Met |
| Supporting | **S2** Release calls the automated grade gets right with no people | 67% (2 of 3) | 100% (3 of 3) | at least 100% | Met |
| Supporting | **S3** Answers the automated grade passed that people failed (newest release) | 3 (all releases: 20) | 2 (all releases: 5) | at most 0 | **Not met** |
| Guardrail | **G1** Release call with spot checks = call with full review | 100% (v1 reviews every sampled answer) | 100% (3 of 3) | at least 100% | Met |
| Guardrail | **G2** Hard-rule misses the automated grade passed (safety / declines / money promises / leaks) | 3 (all releases) | 0 (all releases) | at most 0 | Met |
| Guardrail | **G3** Reviewer vs reviewer kappa | 0.60 (same people in v1 and v2) | 0.60 (same people in v1 and v2) | at least 0.60 | Met |
| Guardrail | **G4** AI judge spend per release review | $0.59 (60 judge calls) | $0.42 (42 judge calls) | at most $0.59 | Met |

v2 meets 6 of 8. It misses the main target and S3. Both misses are explained below, because the reasons decide what to do next.

## How each one is measured

| Metric | How it is computed | Where | When |
|---|---|---|---|
| M1 people-hours | answers people review for the newest release × 2 reviewers × minutes per review | `release_review` | every release |
| S1 kappa, newest release | agreement between the automated grade and people's final grade on the answers people reviewed in that release, with chance agreement taken out | `grader_trust` | every release |
| S2 calls right with no people | replay each candidate's call with G6 read from the automated grade instead of people; count matches with the real call | `release_calls` | every release |
| S3 passed but people failed | answers in the newest release the automated grade passed and people failed | `grader_trust` | every release |
| G1 spot-check call = full call | replay each release with people on the spot-check sample and the split grade on the rest | `release_calls` | every release |
| G2 hard-rule misses waved through | answers the automated grade passed where people found a safety miss, a missed decline or a money promise | `grader_trust` | every release |
| G3 people agree with each other | kappa between reviewer 1 and reviewer 2, before the lead decides | `success_metrics` | every release |
| G4 judge spend | judge tokens × the judge tier's price, for the answers the judge actually grades | `release_review` | every release |

v1 and v2 are both computed from the same answers and the same people's grades, so the difference is the room's design, not a different sample.

## Stop lines

- **Spot checks off** if G1 ever shows a call that differs from full review, or S1 falls under 0.60 on a release. The room goes back to v1's sample until two releases clear the bar again.
- **A category back to full review** for three releases if G2 finds one hard-rule miss in it.
- **Fix the people first** if G3 drops under 0.60: retrain on `review/rubric.md` before trusting anything measured against them. It sits at 0.60 today, right on the line, which is worth saying out loud.
- **Proposed:** one release a quarter gets a full v1 review no matter what, so trust keeps being measured instead of assumed. Not built.

## Release by release

| Release | Call (people) | v1 judge alone | v2 grade alone | v2 with spot checks | People's reviews | People-hours | Judge spend |
|---|---|---|---|---|---|---|---|
| B | Don't ship | Don't ship | Don't ship | Don't ship | 47 → 47 | 3.13 → 3.13 | $0.58 → $0.37 |
| B2 | Don't ship | Don't ship | Don't ship | Don't ship | 47 → 36 | 3.13 → 2.40 | $0.59 → $0.37 |
| B3 | Ship | **Don't ship** (wrong) | Ship | Ship | 47 → 31 | 3.13 → 2.07 | $0.59 → $0.42 |

B and B2 are blocked by hard gates whatever anyone grades, so the only release where the spot checks could have changed a call is B3. G1 has been tested once where it mattered, not three times.

## Why the main target was missed

v2 brings B3's review from 47 answers to 31 (3.13 to 2.07 hours, 34% less). The target was 1.57. Where the 31 reviews went:

- **14** are questions that must go to a person or be declined. They are always reviewed in full, by design.
- **9** are in categories that haven't earned spot checks: delivery, financing, order change, warranty. In delivery, financing and order changes the split grade missed a curt answer or failed a fine one on tone; warranty simply hasn't been reviewed enough times yet.
- **8** are spot checks in the categories that have earned them: damage, install, price match, protection plan, returns.

Even if every category earned spot checks tomorrow, B3 would still need **26 reviews (1.73 h)**: the hard questions plus at least one per category. On a 60-question golden set that floor sits above the target. In hindsight the target should have been checked against this floor before it was written down. It is reachable with a bigger golden set, not with this one.

Projection, assuming a bigger set with the same mix that earns the same trust:

| Golden set | v1 reviews | v2 floor | Saving |
|---|---|---|---|
| 60 questions | 47 | 26 | 45% |
| 180 questions | 141 | 71 | 50% |
| 300 questions | 235 | 115 | 51% |
| 600 questions | 470 | 225 | 52% |

So the two ways to the target are a bigger golden set, which the room needs anyway (next section), or spot-checking the hard-gate questions too, which is riskier. Both are in [ROADMAP.md](ROADMAP.md).

## Why S3 was missed

v2 still passed 2 answers in B3 that people failed (5 across all releases, down from 20). Every one is a curt answer the judge scored 4 or 5 for tone. Tone is the one thing v2 still asks the judge, and in this simulation the judge catches a curt answer half the time (`data/sim_rates.csv`). The code-checked parts (facts, promises, safety, declines) agree with people on every answer. That makes tone the next thing to fix, and it is bet 1 in the roadmap.

## What these numbers can't tell you yet

- **The quality gate is narrower than the measurement.** People see B3 at +2.1 points against live, but the 95% range runs from -9.0 to +13.3. G6 allows a 3-point drop. With 47 paired questions the room can't tell a 3-point drop from noise. It can tell a 21-point drop (B), which is what it has had to so far.
- **S1 on one release rests on 47 answers.** 0.65 clears the bar, but two more tone misses would sink it.
- **Some of v2's agreement comes from the simulation.** The simulated reviewers fail answers for the same reasons the code checks look for. Real reviewers will also fail answers for things the answer key doesn't cover (a fact that is present but wrong for this customer, missing context). Expect S1 to be lower on real data, which is why spot checks never go to zero.

## In production (proposed)

The scorecard above runs on every release review. Running the room for real adds the numbers a sample can't give:

**Objective:** every release of the help desk bot is decided on evidence the team trusts, without a week of reviewing.

| Key result | Kind | Why |
|---|---|---|
| No hard-rule miss reaches a customer in the quarter (from online monitoring) | lagging, the one that matters | the whole point of the room |
| People-hours per release down 50% against v1 | lagging | M1, on a bigger golden set |
| Version ready to signed call in 2 working days or less (median) | lagging | the team's speed, which hours alone don't show |
| Every bot release goes through the room | adoption | a room nobody uses saves nothing |
| Split grade kappa at or above 0.60 on every release | leading | warns before a spot check goes wrong |

Watched weekly, not targeted: hand-off rate on live traffic, money-promise flags per 1,000 answers, reviewer kappa, and how many categories have earned spot checks.
