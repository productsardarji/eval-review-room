# Changelog

Versions here are versions of the review room, not of the help desk bot it reviews (those are A, B, B2
and B3).

## v2, December 22, 2026: split the grade, earn the right to review less

**Why.** v1 did its job on the bot: it caught B, and it showed that B2's fix would cost 13 times live
once hand-offs were counted. But it also showed that the room itself was expensive and leaned on a
grader it couldn't trust. The AI judge agreed with people at kappa 0.17, would have blocked B3 (the
version people rated best), and passed 20 answers people failed, three of them with money promises.
Every release still needed two people on 47 answers. v1 had no way to say whether the room was getting
better at its job, so there was nothing to improve against.

**What I did, in order.**

1. Wrote down what "the room is working" means before changing anything: one main metric (people-hours
   per release call), three supporting ones and four guardrails, with targets, in
   `data/metric_targets.csv`. The main target (halve the hours) and the kappa bar (0.60) came from v1's
   own roadmap and settings, so they weren't picked to fit the result.
2. Read every answer where the judge and people disagreed (36 of them). Two patterns covered almost all
   of it: the judge was being asked to check facts without the answer key, and it was marking down
   short answers and safe hand-offs.
3. First design: keep the judge's pass or fail, let code overrule it on the key checks, and overturn a
   "too brief" fail when every required fact was present. Kappa went to 0.84, but on B3 alone it was
   0.54, under the bar, and the rule depended on matching the judge's free-text reason. Dropped it.
   (`python3 review/what_if.py` reproduces these numbers.)
4. Built design: split the grade. Code with the answer key decides facts, money promises, safety,
   declines and leaks. The judge's tone score decides tone, and nothing else. The judge isn't called on
   answers code already failed or on fixed rule text. Kappa 0.86 overall, 0.65 on B3.
5. Added spot checks: a category that has agreed with people in earlier releases gets a smaller people
   sample. Replayed release by release, so a release never earns trust from its own grades.
6. Put the metrics on the demo page, in `METRICS.md` (generated), in the decision memo, and in the
   evals, so the same numbers appear everywhere.

**Result.** 6 of 8 targets met. Not met: the main metric (2.07 hours against a 1.57-hour target) and
S3 (2 curt answers still passed on B3). Both misses point at the next work: tone is the judge's only
remaining job and its only remaining gap, and a 60-question golden set has a floor of 26 reviews that no
spot-check rule can get under. See [METRICS.md](METRICS.md) and [ROADMAP.md](ROADMAP.md).

**Also changed.**
- `review/room.sql`: Part 2b (the split grade) and Parts 9 to 12 (grader trust, the release replay,
  release costs and calls, the success metrics). The gates are now computed for every version
  (`gate_all`) so each release's call can be replayed; the v1 results are unchanged.
- `data/versions.csv` gained `release_order`; `data/room_settings.csv` gained `min_tone`, `spot_share`,
  `trust_min_reviews`, `trust_min_agree`; `data/metric_targets.csv` is new.
- Evals: 24 → 45 (E11 to E16, P8 to P11, R8 to R18). Unit tests: 21 → 31. Page checks: 27 → 40.
- The demo has a success-metrics scorecard, a release-by-release replay, two spot-check sliders and a
  v2 column in the disagreements table.

## v1, December 14, 2026: the review room

Golden set of 60 questions, four versions of the bot, three kinds of grading (code checks, AI judge,
people), 10 release gates, monthly cost including people's time on hand-offs, the decision memo, and a
demo that runs the same SQL in the browser.
