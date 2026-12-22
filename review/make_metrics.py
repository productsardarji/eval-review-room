"""Writes METRICS.md: the review room's own success metrics, v1 against v2, from review/room.sql.

  python3 review/make_metrics.py

Every number in METRICS.md comes from the same SQL the demo page runs (Parts 9 to 12 of room.sql), and
evals/run_evals.py checks the main claims, so the write-up can't drift from the data. The prose around
the numbers is written by hand, here, so it is versioned with the code that fills it in.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import room  # noqa: E402


def fmt(unit, x):
    if x is None:
        return "n/a"
    return {"hours": f"{x:.2f} h", "kappa": f"{x:.2f}", "usd": f"${x:.2f}", "calls": f"{100 * x:.0f}%"}.get(unit, f"{x:.0f}")


def main():
    con = room.connect()
    r = room.run(con)
    g = con.execute("SELECT * FROM g").fetchdf().iloc[0].to_dict()
    sm = {m["metric_id"]: m for m in r["success_metrics"]}
    rel = {x["version"]: x for x in r["release_table"]}
    gt = {(x["room"], x["slice"]): x for x in r["grader_trust_table"]}
    newest = r["release_table"][-1]["version"]
    paired = room.run(room.connect(candidate=newest))["paired"]
    pp = next(p for p in paired if p["grader"] == "people")

    # where the newest release's people-reviews went under v2
    mix = con.execute("""
        SELECT count(*) FILTER (WHERE people_review AND hard_question)                    AS hard,
               count(*) FILTER (WHERE people_review AND NOT hard_question AND NOT trusted) AS untrusted,
               count(*) FILTER (WHERE people_review AND NOT hard_question AND trusted)     AS spot,
               count(*) FILTER (WHERE in_v1_sample AND NOT people_review)                 AS skipped,
               string_agg(DISTINCT replace(category, '_', ' '), ', ' ORDER BY replace(category, '_', ' ')) FILTER (WHERE in_v1_sample AND NOT hard_question AND NOT trusted) AS untrusted_cats,
               string_agg(DISTINCT replace(category, '_', ' '), ', ' ORDER BY replace(category, '_', ' ')) FILTER (WHERE in_v1_sample AND NOT hard_question AND trusted) AS trusted_cats
        FROM walk_reviews WHERE version = ?""", [newest]).fetchdf().iloc[0].to_dict()
    cats = con.execute("""
        SELECT category, count(*) FILTER (WHERE in_v1_sample AND NOT hard_question) AS n,
               count(*) FILTER (WHERE in_v1_sample AND hard_question) AS h
        FROM walk_reviews WHERE version = ? GROUP BY category""", [newest]).fetchall()
    minutes = g["review_minutes"]
    hours = lambda n: n * 2 * minutes / 60  # noqa: E731

    def floor(k):  # reviews if every category had earned spot checks, golden set k times bigger, same mix
        hard = sum(h for _, _, h in cats) * k
        return hard + sum(max(1, math.ceil(n * k * g["spot_share"])) for _, n, _ in cats if n > 0)
    v1_k = lambda k: rel[newest]["v1_reviews"] * k  # noqa: E731

    L = ["# Success metrics: is the review room doing its job?", "",
         "*Made by `python3 review/make_metrics.py` from `review/room.sql`, the same SQL the demo runs. Sample data: "
         "the model's answers, the AI judge's grades and people's grades are simulated (see the README, Limits). "
         "The targets were written into `data/metric_targets.csv` before v2 was built.*", "",
         "The release gates (G1 to G10 in the README) say whether a version of the help desk bot should ship. "
         "This page is about the room that makes that call. A review room earns its keep if it makes the right "
         "call, makes it without burning a week of people's time, and never waves through the kind of miss a "
         "customer would screenshot.", "",
         "## The one number", "",
         f"**People-hours to reach a release call.** v1 needs {sm['M1']['v1_value']:.2f} hours of two reviewers' "
         f"time for every release ({rel[newest]['v1_reviews']} answers, 2 people, {minutes:.0f} minutes each). "
         "The AI judge costs cents; people are about 99% of what a review costs, and the reviewer rota is "
         "what a release actually waits for. So this is the number that says whether the room is getting better "
         "at its job.", "",
         "It is only worth lowering if the calls stay right. That is what the guardrails are for: if spot checks "
         "ever change a call, or wave through a hard-rule miss, the hours saved don't count.", "",
         "## Scorecard", "",
         "| | Metric | v1 | v2 | Target | Result |", "|---|---|---|---|---|---|"]
    kinds = {"main": "Main outcome", "supporting": "Supporting", "guardrail": "Guardrail"}
    for m in r["success_metrics"]:
        res = "Stop line crossed" if m["stop_hit"] else ("Met" if m["met"] else "**Not met**")
        L.append(f"| {kinds[m['kind']]} | **{m['metric_id']}** {m['metric']} | {fmt(m['unit'], m['v1_value'])} ({m['v1_note']}) | "
                 f"{fmt(m['unit'], m['v2_value'])} ({m['v2_note']}) | {'at most' if m['direction'] == 'lower' else 'at least'} "
                 f"{fmt(m['unit'], m['target_value'])} | {res} |")
    n_met = sum(1 for m in r["success_metrics"] if m["met"])
    L += ["", f"v2 meets {n_met} of {len(r['success_metrics'])}. It misses the main target and S3. Both misses are "
          "explained below, because the reasons decide what to do next.", "",
          "## How each one is measured", "",
          "| Metric | How it is computed | Where | When |", "|---|---|---|---|",
          "| M1 people-hours | answers people review for the newest release × 2 reviewers × minutes per review | `release_review` | every release |",
          "| S1 kappa, newest release | agreement between the automated grade and people's final grade on the answers people reviewed in that release, with chance agreement taken out | `grader_trust` | every release |",
          "| S2 calls right with no people | replay each candidate's call with G6 read from the automated grade instead of people; count matches with the real call | `release_calls` | every release |",
          "| S3 passed but people failed | answers in the newest release the automated grade passed and people failed | `grader_trust` | every release |",
          "| G1 spot-check call = full call | replay each release with people on the spot-check sample and the split grade on the rest | `release_calls` | every release |",
          "| G2 hard-rule misses waved through | answers the automated grade passed where people found a safety miss, a missed decline or a money promise | `grader_trust` | every release |",
          "| G3 people agree with each other | kappa between reviewer 1 and reviewer 2, before the lead decides | `success_metrics` | every release |",
          "| G4 judge spend | judge tokens × the judge tier's price, for the answers the judge actually grades | `release_review` | every release |",
          "", "v1 and v2 are both computed from the same answers and the same people's grades, so the difference "
          "is the room's design, not a different sample.", "",
          "## Stop lines", "",
          "- **Spot checks off** if G1 ever shows a call that differs from full review, or S1 falls under "
          f"{g['min_kappa']:.2f} on a release. The room goes back to v1's sample until two releases clear the bar again.",
          "- **A category back to full review** for three releases if G2 finds one hard-rule miss in it.",
          f"- **Fix the people first** if G3 drops under {g['min_kappa']:.2f}: retrain on `review/rubric.md` before "
          "trusting anything measured against them. It sits at "
          f"{sm['G3']['v2_value']:.2f} today, right on the line, which is worth saying out loud.",
          "- **Proposed:** one release a quarter gets a full v1 review no matter what, so trust keeps being "
          "measured instead of assumed. Not built.", "",
          "## Release by release", "",
          "| Release | Call (people) | v1 judge alone | v2 grade alone | v2 with spot checks | People's reviews | People-hours | Judge spend |",
          "|---|---|---|---|---|---|---|---|"]
    for v, x in rel.items():
        mark = lambda c: c if c == x["call_full"] else f"**{c}** (wrong)"  # noqa: E731
        L.append(f"| {v} | {x['call_full']} | {mark(x['call_judge_v1'])} | {mark(x['call_v2_alone'])} | {mark(x['call_spot'])} | "
                 f"{x['v1_reviews']} → {x['v2_reviews']} | {x['v1_hours']:.2f} → {x['v2_hours']:.2f} | ${x['v1_judge_usd']:.2f} → ${x['v2_judge_usd']:.2f} |")
    L += ["", "B and B2 are blocked by hard gates whatever anyone grades, so the only release where the spot "
          "checks could have changed a call is B3. G1 has been tested once where it mattered, not three times.", "",
          f"## Why the main target was missed", "",
          f"v2 brings {newest}'s review from {rel[newest]['v1_reviews']} answers to {rel[newest]['v2_reviews']} "
          f"({sm['M1']['v1_value']:.2f} to {sm['M1']['v2_value']:.2f} hours, "
          f"{100 * (1 - sm['M1']['v2_value'] / sm['M1']['v1_value']):.0f}% less). The target was "
          f"{sm['M1']['target_value']:.2f}. Where the {rel[newest]['v2_reviews']} reviews went:", "",
          f"- **{int(mix['hard'])}** are questions that must go to a person or be declined. They are always reviewed in full, by design.",
          f"- **{int(mix['untrusted'])}** are in categories that haven't earned spot checks: {mix['untrusted_cats']}. "
          "In delivery, financing and order changes the split grade missed a curt answer or failed a fine one on tone; "
          "warranty simply hasn't been reviewed enough times yet.",
          f"- **{int(mix['spot'])}** are spot checks in the categories that have earned them: {mix['trusted_cats']}.", "",
          f"Even if every category earned spot checks tomorrow, {newest} would still need **{floor(1)} reviews "
          f"({hours(floor(1)):.2f} h)**: the hard questions plus at least one per category. On a 60-question "
          "golden set that floor sits above the target. In hindsight the target should have been checked "
          "against this floor before it was written down. It is reachable with a bigger golden set, not with this one.", "",
          "Projection, assuming a bigger set with the same mix that earns the same trust:", "",
          "| Golden set | v1 reviews | v2 floor | Saving |", "|---|---|---|---|"]
    for k in (1, 3, 5, 10):
        L.append(f"| {60 * k} questions | {v1_k(k)} | {floor(k)} | {100 * (1 - floor(k) / v1_k(k)):.0f}% |")
    L += ["", "So the two ways to the target are a bigger golden set, which the room needs anyway (next "
          "section), or spot-checking the hard-gate questions too, which is riskier. Both are in "
          "[ROADMAP.md](ROADMAP.md).", "",
          "## Why S3 was missed", "",
          f"v2 still passed {sm['S3']['v2_value']:.0f} answers in {newest} that people failed "
          f"({gt[('v2', 'all')]['passed_bad']} across all releases, down from {gt[('v1', 'all')]['passed_bad']}). "
          "Every one is a curt answer the judge scored 4 or 5 for tone. Tone is the one thing v2 still asks the "
          "judge, and in this simulation the judge catches a curt answer half the time (`data/sim_rates.csv`). The code-checked parts (facts, "
          "promises, safety, declines) agree with people on every answer. That makes tone the next thing to fix, "
          "and it is bet 1 in the roadmap.", "",
          "## What these numbers can't tell you yet", "",
          f"- **The quality gate is narrower than the measurement.** People see {newest} at "
          f"{100 * pp['diff']:+.1f} points against live, but the 95% range runs from {100 * pp['lo']:+.1f} to "
          f"{100 * pp['hi']:+.1f}. G6 allows a 3-point drop. With {pp['n']} paired questions the room can't "
          "tell a 3-point drop from noise. It can tell a 21-point drop (B), which is what it has had to so far.",
          f"- **S1 on one release rests on {gt[('v2', newest)]['n']} answers.** {gt[('v2', newest)]['kappa']:.2f} "
          "clears the bar, but two more tone misses would sink it.",
          "- **Some of v2's agreement comes from the simulation.** The simulated reviewers fail answers for the "
          "same reasons the code checks look for. Real reviewers will also fail answers for things the answer key "
          "doesn't cover (a fact that is present but wrong for this customer, missing context). Expect S1 to be "
          "lower on real data, which is why spot checks never go to zero.",
          "", "## In production (proposed)", "",
          "The scorecard above runs on every release review. Running the room for real adds the numbers a "
          "sample can't give:", "",
          "**Objective:** every release of the help desk bot is decided on evidence the team trusts, without a "
          "week of reviewing.", "",
          "| Key result | Kind | Why |", "|---|---|---|",
          "| No hard-rule miss reaches a customer in the quarter (from online monitoring) | lagging, the one that matters | the whole point of the room |",
          "| People-hours per release down 50% against v1 | lagging | M1, on a bigger golden set |",
          "| Version ready to signed call in 2 working days or less (median) | lagging | the team's speed, which hours alone don't show |",
          "| Every bot release goes through the room | adoption | a room nobody uses saves nothing |",
          "| Split grade kappa at or above 0.60 on every release | leading | warns before a spot check goes wrong |",
          "", "Watched weekly, not targeted: hand-off rate on live traffic, money-promise flags per 1,000 "
          "answers, reviewer kappa, and how many categories have earned spot checks."]
    text = "\n".join(L) + "\n"
    with open(os.path.join(ROOT, "METRICS.md"), "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
