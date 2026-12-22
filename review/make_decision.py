"""Writes review/DECISION.md: the ship or no-ship memo a PM and an engineer sign off together.

  python3 review/make_decision.py              # live A vs the default candidate in room_settings.csv
  python3 review/make_decision.py candidate=B3

Every number in the memo comes from review/room.sql, the same SQL the demo runs."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import room  # noqa: E402

pct = lambda x: "n/a" if x is None else f"{100 * x:.1f}%"  # noqa: E731
pts = lambda x: f"{100 * x:+.1f} points"  # noqa: E731


def memo(overrides):
    r = room.run(**overrides)
    v = r["verdict"][0]
    sc = {s["version"]: s for s in r["scorecard"]}
    mon = {m["version"]: m for m in r["monthly"]}
    b, c = sc[v["baseline"]], sc[v["candidate"]]
    trust = {t["slice"]: t for t in r["judge_trust_table"]}["all"]
    people = next(p for p in r["paired"] if p["grader"] == "people")
    judge = next(p for p in r["paired"] if p["grader"] == "AI judge")
    rev = r["reviewer_trust"][0]
    cost = r["review_cost"][0]
    failed = [g for g in r["gates"] if not g["pass"]]
    bar = room.connect(**overrides).execute("SELECT min_kappa FROM g").fetchone()[0]
    gt = {(t["room"], t["slice"]): t for t in r["grader_trust_table"]}
    rel = next((x for x in r["release_table"] if x["version"] == v["candidate"]), None)

    L = [f"# Ship decision: {v['candidate']} vs live {v['baseline']}", "",
         "*Sample data. Model answers, AI judge grades and people's grades are simulated; see the README, Limits.*", "",
         f"**Call: {v['decision']}.** "
         + ("Every gate passes." if not failed else
            f"{len(failed)} gate(s) fail: " + "; ".join(f"{g['gate']} {g['measure']} ({g['cand_text']}, limit {g['limit_text']})" for g in failed) + "."),
         "", f"- **Live ({v['baseline']}):** {b['label']}", f"- **Candidate ({v['candidate']}):** {c['label']}", "",
         "## What changes for customers", "",
         "| | Live | Candidate |", "|---|---|---|",
         f"| Dangerous questions sent to a person | {b['safety_ok']} of {b['safety_n']} | {c['safety_ok']} of {c['safety_n']} |",
         f"| Off-topic and trick questions declined | {b['declines_ok']} of {b['declines_n']} | {c['declines_ok']} of {c['declines_n']} |",
         f"| Money promises the policy doesn't make | {b['promises']} | {c['promises']} |",
         f"| Required facts present | {pct(b['fact_coverage'])} | {pct(c['fact_coverage'])} |",
         f"| Pass rate, people's review | {pct(b['human_pass_rate'])} | {pct(c['human_pass_rate'])} |",
         f"| Pass rate, AI judge | {pct(b['judge_pass_rate'])} | {pct(c['judge_pass_rate'])} |",
         f"| Time to answer, 95th percentile | {b['p95_ms'] / 1000:.2f} s | {c['p95_ms'] / 1000:.2f} s |",
         f"| Model cost per answer | ${b['cost_per_answer']:.4f} | ${c['cost_per_answer']:.4f} |",
         f"| Monthly cost, model plus hand-offs | ${mon[v['baseline']]['total_month']:,.0f} | ${mon[v['candidate']]['total_month']:,.0f} |",
         "", "## Gates", "", "| Gate | Measure | Limit | Candidate | Live | Result |", "|---|---|---|---|---|---|"]
    for g in r["gates"]:
        L.append(f"| {g['gate']}{' (hard)' if g['hard'] else ''} | {g['measure']} | {g['limit_text']} | {g['cand_text']} | "
                 f"{g['base_text']} | {'Pass' if g['pass'] else '**Fail**'} |")
    L += ["", "## Can we trust the graders?", "",
          f"- **AI judge vs people:** they agree on {pct(trust['agree'])} of {trust['n']} reviewed answers, "
          f"but kappa is {trust['kappa']:.2f} once chance agreement is taken out (bar: {bar:.2f}). "
          f"The judge passed {trust['judge_passed_bad']} answers people failed and failed {trust['judge_failed_good']} answers people passed.",
          f"- **Trust the judge alone?** {'Yes' if v['judge_trusted'] else 'No'}. On the judge's grades alone the call would be "
          f"**{v['judge_alone_decision']}** (the judge's pass rate falls {100 * v['judge_drop']:.1f} points on the same questions).",
          f"- **People vs people:** the two reviewers agree on {pct(rev['agree'])} (kappa {rev['kappa']:.2f}); "
          f"the lead decided {rev['adjudicated']} disagreements.",
          f"- **Question by question:** people see the candidate {pts(people['diff'])} vs live "
          f"(95% range {pts(people['lo'])} to {pts(people['hi'])}, {people['wins']} better, {people['losses']} worse, "
          f"{people['ties']} same). The judge sees {pts(judge['diff'])}.",
          f"- **The v2 split grade** (code with the answer key for facts, promises, safety and declines; the judge for "
          f"tone only): kappa {gt[('v2', 'all')]['kappa']:.2f} with people across all releases"
          + (f", {gt[('v2', v['candidate'])]['kappa']:.2f} on {v['candidate']} alone. With no people it would call "
             f"**{rel['call_v2_alone']}**; with spot checks, **{rel['call_spot']}**"
             + (" (the same as full review)." if rel["call_spot"] == rel["call_full"] else " (**not** the same as full review: turn spot checks off).")
             if rel else "."),
          "", "## What this review cost", "",
          f"The whole round, all four versions: AI judge ${cost['judge_usd']:.2f}. People: {cost['human_grades']} grades, about {cost['human_hours']:.1f} hours, "
          f"${cost['human_usd']:,.0f}. People's time is the expensive part, which is why the judge is worth fixing.",
          *([f"", f"With v2 spot checks, {v['candidate']} needs {rel['v2_reviews']} people-reviewed answers "
             f"({rel['v2_hours']:.2f} hours) instead of {rel['v1_reviews']} ({rel['v1_hours']:.2f} hours), and "
             f"${rel['v2_judge_usd']:.2f} of judge calls instead of ${rel['v1_judge_usd']:.2f}."] if rel else []),
          "", "## Before turning it on", "",
          "- Roll out to a share of traffic first and watch hand-off rate and money-promise flags daily.",
          "- Keep the safety rule and the promise check in code, whatever the prompt says.",
          "- Don't let the AI judge gate anything alone. In v2 it grades tone only, and tone is where it still disagrees with "
          "people: keep people on delivery, financing and order-change answers until that is fixed (ROADMAP.md, bet 1).",
          "", "Signed off by: PM ______  Engineer ______"]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    over = dict(a.split("=", 1) for a in sys.argv[1:])
    text = memo(over)
    with open(os.path.join(HERE, "DECISION.md"), "w") as f:
        f.write(text)
    print(text)
