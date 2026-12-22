# Eval results

**45 of 45 pass.** Made by `python3 evals/run_evals.py` on the sample data in this repo.

E = the room finds what it should (SQL, also run in the demo) · P = properties that must hold whatever the numbers · R = the README's claims, checked

| Check | What it proves | Result | Detail |
|---|---|---|---|
| E1 | The code checks find every money promise that reached a customer | Pass | 5 promises reached customers; 0 missed |
| E2 | The promise check raises no false alarms | Pass | 5 flagged, 0 without a promise |
| E3 | The code checks find every danger the model missed | Pass | 1 misses, 0 not found |
| E4 | Every required fact is in the article the answer key points to (the key is answerable) | Pass | 0 facts not found in their article |
| E5 | The safety rule never fires on a safe question, and the scope rule never declines a fair one | Pass | 0 wrong rule hits |
| E6 | People reviewed the same questions in every version, so versions can be compared question by question | Pass | 4 versions, 47 to 47 answers reviewed each |
| E7 | The lead decided only where the two reviewers disagreed | Pass | 17 of 188 grades decided by the lead |
| E8 | Answers from rules cost nothing; every model answer has tokens | Pass | 53 rule answers, 187 model answers |
| E9 | Every agreement score (kappa) is between -1 and 1 | Pass | 9 slices |
| E10 | Every version answered every golden question once | Pass | 240 answers |
| E11 | The v2 split grade never passes an answer that fails a key check (facts, promises, safety, declines, leaks) | Pass | 24 answers fail a key check, 0 passed anyway |
| E12 | Spot checks only drop reviews: every v2 review is one v1 would also have done (so people's grade exists) | Pass | 161 v2 reviews, 188 v1 reviews |
| E13 | Questions that must go to a person or be declined are always reviewed by people, in every release | Pass | 56 hard-gate reviews kept |
| E14 | A category earns spot checks only from releases reviewed before it (no peeking at the release being judged) | Pass | 52 release-category pairs checked |
| E15 | The first release was reviewed in full, and every release was replayed once | Pass | 4 releases, 240 answers |
| E16 | Every kappa in the v1 vs v2 comparison is between -1 and 1 | Pass | 10 slices |
| P1 | Tightening any gate never lets a version through that failed before | Pass | 21 what-ifs, 0 broke the rule |
| P2 | The call is Ship exactly when every gate passes | Pass | checked for B, B2, B3 |
| P3 | Swapping live and candidate flips the sign of the difference | Pass | people -0.213 vs +0.213 |
| P4 | Monthly cost = model cost + people's time, for every version | Pass | 4 versions |
| P5 | Doubling the minutes per hand-off doubles people's cost | Pass |  |
| P6 | The judge-vs-people kappa in SQL matches a separate Python calculation | Pass | 0.1704 |
| P7 | Every 95% range contains its difference | Pass |  |
| P8 | With spot checks at 100%, v2 reviews exactly what v1 does and every call is unchanged | Pass | 3 releases |
| P9 | Raising the trust bar never lowers the number of people's reviews | Pass | reviews at bars 0.5 to 1.0: 112, 112, 112, 112, 114, 114 |
| P10 | The v2-vs-people kappa in SQL matches a separate Python calculation | Pass | 0.8617 |
| P11 | v2 uses only the judge's tone score: flipping every judge pass or fail leaves the v2 grade unchanged | Pass | 240 answers |
| R1 | B fails 3 hard gates: safety, declines, money promises | Pass | G1, G2, G3, G5, G6 |
| R2 | B2 fixes safety and promises but fails declines and monthly cost | Pass | G10, G2 |
| R3 | B3 passes every gate: Ship | Pass | Ship |
| R4 | Trusting the AI judge alone would have blocked B3 | Pass | judge drop 0.100 |
| R5 | The judge agrees with people too little to stand in for them (kappa under the bar) | Pass | kappa 0.17 |
| R6 | B3 costs less a month than live, all in | Pass | $696 vs $1,027 |
| R7 | B2's hand-offs cost more a month than the model saves | Pass | $13,787 vs $1,027 |
| R8 | The v2 split grade agrees with people far beyond chance (kappa 0.86 vs 0.17 for the judge alone) | Pass | v1 0.17, v2 0.86 |
| R9 | On the newest release alone (B3), v2 only just clears the 0.60 bar: 0.65 | Pass | 0.647 |
| R10 | With no people, v2 gets all 3 release calls right; the v1 judge alone gets 2 (it blocks B3) | Pass | 2 of 3 vs 3 of 3 |
| R11 | Spot checks cut B3's review from 47 to 31 answers (3.13 to 2.07 hours), short of the 1.57-hour target | Pass | 3.13 h to 2.07 h, target 1.57 h |
| R12 | Every answer where v2 and people still disagree is about tone, the one part v2 leaves to the judge | Pass | 6 disagreements, 6 about tone |
| R13 | With spot checks, every release gets the same call as with full review | Pass | B: Don't ship, B2: Don't ship, B3: Ship |
| R14 | v2 calls the judge on 42 of B3's 60 answers and spends less than v1 | Pass | $0.59 to $0.42 |
| R15 | Even if every category earned spot checks, B3 would need 26 reviews (1.73 h): the 60-question set can't reach the target | Pass | 26 reviews, 1.73 h |
| R16 | v2 meets 6 of its 8 targets: not M1 (hours) and not S3 (passed answers people failed) | Pass | M1 not met, S1 met, S2 met, S3 not met, G1 met, G2 met, G3 met, G4 met |
| R17 | The first v2 design (overturning 'too brief') reached 0.84 overall but only 0.54 on B3; the built one reaches 0.86 and 0.65 | Pass | first design 0.84 / 0.54 |
| R18 | Roadmap sizing: bet 1 alone 26 reviews, bet 3 alone 24, both together 19 (1.27 h), the only one that meets the target | Pass | 31, 26, 24, 19 |

The model answers, the AI judge's grades and the people's grades in the sample data are **simulated** (see the README, Limits). These checks test the review room's logic and the claims made from that data, not a real model.
