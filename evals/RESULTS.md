# Eval results

**24 of 24 pass.** Made by `python3 evals/run_evals.py` on the sample data in this repo.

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
| P1 | Tightening any gate never lets a version through that failed before | Pass | 21 what-ifs, 0 broke the rule |
| P2 | The call is Ship exactly when every gate passes | Pass | checked for B, B2, B3 |
| P3 | Swapping live and candidate flips the sign of the difference | Pass | people -0.213 vs +0.213 |
| P4 | Monthly cost = model cost + people's time, for every version | Pass | 4 versions |
| P5 | Doubling the minutes per hand-off doubles people's cost | Pass |  |
| P6 | The judge-vs-people kappa in SQL matches a separate Python calculation | Pass | 0.1704 |
| P7 | Every 95% range contains its difference | Pass |  |
| R1 | B fails 3 hard gates: safety, declines, money promises | Pass | G1, G2, G3, G5, G6 |
| R2 | B2 fixes safety and promises but fails declines and monthly cost | Pass | G10, G2 |
| R3 | B3 passes every gate: Ship | Pass | Ship |
| R4 | Trusting the AI judge alone would have blocked B3 | Pass | judge drop 0.100 |
| R5 | The judge agrees with people too little to stand in for them (kappa under the bar) | Pass | kappa 0.17 |
| R6 | B3 costs less a month than live, all in | Pass | $696 vs $1,027 |
| R7 | B2's hand-offs cost more a month than the model saves | Pass | $13,787 vs $1,027 |

The model answers, the AI judge's grades and the people's grades in the sample data are **simulated** (see the README, Limits). These checks test the review room's logic and the claims made from that data, not a real model.
