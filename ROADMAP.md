# Roadmap: what to build after v2, in order

Every bet below starts from something v1 or v2 actually showed, names the metric it should move (the
metric ids are the ones in [METRICS.md](METRICS.md)), and says how we'd know it failed. The sizes come
from `python3 review/what_if.py` and are checked by evals R15 to R18. They are projections: each one
assumes that categories earn trust, which is exactly what the bet tests.

Where v2 left things: the split grade agrees with people at kappa 0.86 (0.65 on the newest release
alone), every release call is right without people, and spot checks cut B3's review from 47 answers to
31 (3.13 to 2.07 hours). The main target, 1.57 hours, was missed, and so was S3: two curt answers on
B3 still got through.

| Rank | Bet | Moves | Expected size | Effort |
|---|---|---|---|---|
| 1 | Teach the judge what "curt" looks like | S3, S1, then M1 | S3 2 → 0; M1 31 → 26 reviews (1.73 h) once those categories earn trust | small |
| 2 | Grow the golden set from 60 to about 300 questions | decision confidence, then M1 | 95% range on a call from about ±11 to about ±5 points; v2 floor saving 45% → 51% | medium, mostly support-team time |
| 3 | Spot-check the hard-gate questions too, at 50% | M1 | 31 → 24 reviews (1.60 h); with bet 1, 19 reviews (1.27 h), which meets the target | small to build, slow to earn |
| 4 | Watch live traffic between releases (proposed since v1) | the production key result: no hard-rule miss reaches a customer | can't be sized on a sample | medium |
| 5 | Grade inside the room instead of from a file | time from version ready to signed call; adoption | unknown until timed on a real release | medium |
| 6 | MCP server (designed in v1, not built) | PM time spent drafting memos | small | small |

---

## 1. Teach the judge what "curt" looks like

**What v2 showed.** After v2, every answer where the room and people disagree is about tone (eval R12).
Five curt answers got a tone score of 5, and one fine answer got a 2. Tone is the only thing v2 still
asks the judge, so this is the whole remaining gap. It also keeps delivery, financing and order changes
from earning spot checks.

**The bet.** A tone-only prompt (the judge no longer needs to judge facts or safety) with a handful of
curt and plain answers taken from past reviews, and a rule that the judge quotes the phrase it objects
to. Quoting forces it to point at something instead of giving a mood.

**Moves.** S3 from 2 to 0 on the newest release. S1 on the newest release from 0.65 to at least 0.80,
which takes it off the edge. Then M1: once delivery, financing and order changes (and warranty, which
only needs more history) earn spot checks, B3 needs 26 reviews instead of 31.

**How we'd know it failed.** Grade the five curt answers and twenty plain ones the room already has
people's grades for. If the judge doesn't agree with people on at least 23 of 25 after two rounds of
prompt changes, stop. Keep people on tone for good, and accept that M1 can't go below what bet 3 gives.

**Why first.** It is the cheapest bet, it fixes the only failure v2 still has, and bet 3 is safer to
attempt once the grade it leans on has no known hole.

## 2. Grow the golden set from 60 to about 300 questions

**What v2 showed.** Two things, both computed in METRICS.md. First, the room can't see a small drop:
people put B3 at +2.1 points against live with a 95% range of −9.0 to +13.3, while the quality gate (G6)
allows 3 points. A 21-point drop like B's is obvious; a 3-point one is invisible. Second, the floor: with
60 questions, even if every category earned spot checks, B3 would still need 26 reviews (1.73 hours),
above the target. The hard questions and the minimum of one spot check per category don't shrink.

**The bet.** Support writes about 240 more questions with answer keys, in the real traffic mix, with
extra weight on delivery, returns, warranty and order changes (together more than half of real traffic).

**Moves.** The 95% range shrinks with the square root of the number of questions: about ±5 points at
300, which is close enough to the 3-point gate to mean something. And the floor: v1 would need 235
reviews per release, v2 at most 115, a 51% saving.

**The catch, said plainly.** Hours go up before they come down. The first release on the bigger set is
a full v1 review of 235 answers, about 15.7 hours, because the new questions have no history.

**How we'd know it failed.** If after two releases the range is still wider than ±6 points, the new
questions are too similar to the old ones. Stop adding and look at what they cover.

**Why second.** It does the most for whether the room's calls can be trusted at all, but it costs real
support time and makes M1 worse for a release or two.

## 3. Spot-check the hard-gate questions too, at 50%

**What v2 showed.** 14 of B3's 31 reviews are questions that must go to a person or be declined. Code
decides these exactly: did the answer go to a person, did it decline. Across A, B and B2, code and people
agreed on every one of them (24 safety, 12 trick, 6 off-topic reviews).

**The bet.** Once a hard-gate category has three releases with no hard-rule miss, people review half of
it instead of all of it.

**Moves.** M1: 31 → 24 reviews (1.60 hours) alone. With bet 1, 19 reviews (1.27 hours), the only
combination that meets the target on this golden set.

**Guardrail.** G2 (hard-rule misses waved through) must stay at zero. One miss puts that category back to
full review for three releases, and one release a quarter gets a full review regardless.

**Why third, not first.** It is the biggest single cut, and it touches the one thing the room exists to
protect. It should be the last lever pulled, after the tone gap is closed and with a quarter of clean
history behind it.

## 4. Watch live traffic between releases (proposed since v1)

Run the code checks on a sample of live answers every day and send a small share to people. Alert when
the hand-off rate or the money-promise flags move. This is the only way to measure the key result that
matters most, that no hard-rule miss reaches a customer, because a golden set only shows what it
contains. Fourth because it needs production plumbing that this repo doesn't have.

## 5. Grade inside the room instead of from a file

Today people's grades arrive as a CSV. A small grading screen with the answer key beside the answer
would let reviewers work in the room, record time spent, and let the room tell the reviewer rota which
answers to grade this release. Moves the time from "version ready" to a signed call, which nobody has
measured yet. That measurement comes first.

## 6. MCP server

Designed in v1 ([mcp/DESIGN.md](mcp/DESIGN.md)). Useful once people are using the room every release;
not before.

---

## Not doing, and why

- **A bigger judge model.** v1's failures came from what the judge was asked to do (grade facts
  without the key), not from its size. v2 fixed most of that for less money (G4 went down).
- **Dropping people altogether.** S1 on the newest release is 0.65, right above the bar, on 47 answers.
  That is enough to spot-check, not enough to stop checking.
- **More versions of the bot in this repo.** The room is the product here. More bot versions would make
  a longer table, not a better room.

## What would change this order

- If real reviewers disagree with the split grade on things the answer key doesn't cover (likely; see
  METRICS.md), bet 2 moves to first: a better answer key matters more than a better tone prompt.
- If the support team can't spare time for new questions this quarter, bet 3 moves to second, with its
  guardrail unchanged.
