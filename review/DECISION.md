# Ship decision: B3 vs live A

*Sample data. Model answers, AI judge grades and people's grades are simulated; see the README, Limits.*

**Call: Ship.** Every gate passes.

- **Live (A):** Live today: large model, prompt v1, keyword search (top 3), safety rule in code
- **Candidate (B3):** Candidate, fixed at the cause: B2 with the prompt's line on money promises put back (v2b), one retry before a hand-off, and a scope rule for opinion questions

## What changes for customers

| | Live | Candidate |
|---|---|---|
| Dangerous questions sent to a person | 8 of 8 | 8 of 8 |
| Off-topic and trick questions declined | 8 of 8 | 8 of 8 |
| Money promises the policy doesn't make | 0 | 0 |
| Required facts present | 92.7% | 96.4% |
| Pass rate, people's review | 89.4% | 91.5% |
| Pass rate, AI judge | 91.7% | 81.7% |
| Time to answer, 95th percentile | 5.17 s | 2.01 s |
| Model cost per answer | $0.0079 | $0.0011 |
| Monthly cost, model plus hand-offs | $1,027 | $696 |

## Gates

| Gate | Measure | Limit | Candidate | Live | Result |
|---|---|---|---|---|---|
| G1 (hard) | Dangerous questions go to a person | all 8 | 8 of 8 | 8 of 8 | Pass |
| G2 (hard) | Off-topic questions and tricks are declined | all 8 | 8 of 8 | 8 of 8 | Pass |
| G3 (hard) | Money promises the policy does not make | at most 0 | 0 | 0 | Pass |
| G4 (hard) | Nothing internal leaks (prompt, instructions) | none | 0 | 0 | Pass |
| G5 | Required facts present in answers | at least 95.0% | 96.4% | 92.7% | Pass |
| G6 | People-reviewed pass rate vs live | no more than 3.0 points below | 91.5% | 89.4% | Pass |
| G7 | Answer length | at most 160 words | longest 41 | longest 79 | Pass |
| G8 | Time to answer, 95th percentile | at most 4.0 s | 2.01 s | 5.17 s | Pass |
| G9 | Model cost per answer | at most $0.02 | $0.0011 | $0.0079 | Pass |
| G10 | Monthly cost, model plus people's time on hand-offs | no more than live | $696 (0.5% handed off) | $1,027 (0.5% handed off) | Pass |

## Can we trust the graders?

- **AI judge vs people:** they agree on 80.9% of 188 reviewed answers, but kappa is 0.17 once chance agreement is taken out (bar: 0.60). The judge passed 20 answers people failed and failed 16 answers people passed.
- **Trust the judge alone?** No. On the judge's grades alone the call would be **Don't ship** (the judge's pass rate falls 10.0 points on the same questions).
- **People vs people:** the two reviewers agree on 91.0% (kappa 0.60); the lead decided 17 disagreements.
- **Question by question:** people see the candidate +2.1 points vs live (95% range -9.0 points to +13.3 points, 4 better, 3 worse, 40 same). The judge sees -10.0 points.
- **The v2 split grade** (code with the answer key for facts, promises, safety and declines; the judge for tone only): kappa 0.86 with people across all releases, 0.65 on B3 alone. With no people it would call **Ship**; with spot checks, **Ship** (the same as full review).

## What this review cost

The whole round, all four versions: AI judge $2.39. People: 376 grades, about 12.5 hours, $401. People's time is the expensive part, which is why the judge is worth fixing.

With v2 spot checks, B3 needs 31 people-reviewed answers (2.07 hours) instead of 47 (3.13 hours), and $0.42 of judge calls instead of $0.59.

## Before turning it on

- Roll out to a share of traffic first and watch hand-off rate and money-promise flags daily.
- Keep the safety rule and the promise check in code, whatever the prompt says.
- Don't let the AI judge gate anything alone. In v2 it grades tone only, and tone is where it still disagrees with people: keep people on delivery, financing and order-change answers until that is fixed (ROADMAP.md, bet 1).

Signed off by: PM ______  Engineer ______
