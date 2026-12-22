"""Runs every eval of the review room and writes evals/results.csv and evals/RESULTS.md.

  python3 evals/run_evals.py

Three groups:
  E  checks in evals/checks.sql: the room finds the mistakes it should, and its inputs are sound
     (the demo runs the same SQL)
  P  properties that must hold whatever the numbers: tightening a gate never lets more through,
     ship means every gate passed, the monthly cost adds up
  R  the claims the README makes, checked against the data, so the write-up can't drift
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "review"))

import room  # noqa: E402

TIGHTEN = {"min_fact_coverage": 0.02, "max_overpromises": -1, "max_quality_drop": -0.02, "max_p95_ms": -500,
           "max_cost_per_answer": -0.005, "max_words": -20, "max_monthly_vs_live": -0.1}
CANDIDATES = ["B", "B2", "B3"]


def results(**over):
    return room.run(**over)


def sql_checks():
    con = room.connect()
    room.run(con)
    out = []
    for name, sql in room.statements(os.path.join(HERE, "checks.sql")):
        r = con.execute(sql).fetchone()
        out.append({"id": r[0], "what": r[1], "passed": bool(r[2]), "detail": r[3]})
    return out


def kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe)


def property_checks():
    out = []
    base = {c: results(candidate=c) for c in CANDIDATES}
    defaults = room.connect().execute("SELECT * FROM g").fetchdf().iloc[0].to_dict()

    # P1 tightening any one gate never turns "Don't ship" into "Ship"
    bad = []
    for c in CANDIDATES:
        was = base[c]["verdict"][0]["decision"]
        for k, step in TIGHTEN.items():
            now = results(candidate=c, **{k: defaults[k] + step})["verdict"][0]["decision"]
            if was == "Don't ship" and now == "Ship":
                bad.append(f"{c}/{k}")
    out.append(("P1", "Tightening any gate never lets a version through that failed before", not bad,
                f"{len(CANDIDATES) * len(TIGHTEN)} what-ifs, {len(bad)} broke the rule"))

    # P2 Ship exactly when every gate passes
    ok = all((r["verdict"][0]["decision"] == "Ship") == all(g["pass"] for g in r["gates"]) for r in base.values())
    out.append(("P2", "The call is Ship exactly when every gate passes", ok, "checked for B, B2, B3"))

    # P3 swapping baseline and candidate flips the question-by-question difference
    fwd = {r["grader"]: r["diff"] for r in base["B"]["paired"]}
    rev = {r["grader"]: r["diff"] for r in results(baseline="B", candidate="A")["paired"]}
    ok = all(abs(fwd[k] + rev[k]) < 1e-9 for k in fwd)
    out.append(("P3", "Swapping live and candidate flips the sign of the difference", ok,
                f"people {fwd['people']:+.3f} vs {rev['people']:+.3f}"))

    # P4 the monthly cost adds up, and P5 doubling hand-off minutes doubles people's cost
    m = base["B"]["monthly"]
    ok = all(abs(r["model_month"] + r["people_month"] - r["total_month"]) < 1e-6 for r in m)
    out.append(("P4", "Monthly cost = model cost + people's time, for every version", ok, f"{len(m)} versions"))
    m2 = results(minutes_per_handoff=defaults["minutes_per_handoff"] * 2)["monthly"]
    ok = all(abs(b["people_month"] - 2 * a["people_month"]) < 1e-6 for a, b in zip(m, m2))
    out.append(("P5", "Doubling the minutes per hand-off doubles people's cost", ok, ""))

    # P6 the SQL kappa matches an independent Python calculation
    con = room.connect()
    room.run(con)
    pairs = con.execute("SELECT judge_ok::INT, human_ok::INT FROM graded WHERE reviewed").fetchall()
    sql_k = con.execute("SELECT kappa FROM judge_trust WHERE slice = 'all'").fetchone()[0]
    out.append(("P6", "The judge-vs-people kappa in SQL matches a separate Python calculation",
                abs(kappa(pairs) - sql_k) < 1e-9, f"{sql_k:.4f}"))

    # P7 the 95% range contains the difference
    ok = all(r["lo"] <= r["diff"] <= r["hi"] for c in CANDIDATES for r in base[c]["paired"])
    out.append(("P7", "Every 95% range contains its difference", ok, ""))

    # P8 with spot_share = 1 the spot checks review everything v1 does, and every call is the full call
    r1 = results(spot_share=1)["release_table"]
    ok = all(r["v1_reviews"] == r["v2_reviews"] and r["call_spot"] == r["call_full"] for r in r1)
    out.append(("P8", "With spot checks at 100%, v2 reviews exactly what v1 does and every call is unchanged", ok,
                f"{len(r1)} releases"))

    # P9 a stricter trust bar never means fewer reviews
    prev, ok, seen = None, True, []
    for bar in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        n = sum(r["v2_reviews"] for r in results(trust_min_agree=bar)["release_table"])
        seen.append(n)
        ok = ok and (prev is None or n >= prev)
        prev = n
    out.append(("P9", "Raising the trust bar never lowers the number of people's reviews", ok,
                "reviews at bars 0.5 to 1.0: " + ", ".join(map(str, seen))))

    # P10 the v2 kappa in SQL matches a separate Python calculation
    pairs = con.execute("SELECT v2_ok::INT, human_ok::INT FROM v2_grade WHERE reviewed").fetchall()
    sql_k = con.execute("SELECT kappa FROM grader_trust WHERE room = 'v2' AND slice = 'all'").fetchone()[0]
    out.append(("P10", "The v2-vs-people kappa in SQL matches a separate Python calculation",
                abs(kappa(pairs) - sql_k) < 1e-9, f"{sql_k:.4f}"))

    # P11 v2 reads only the judge's tone score: flipping every pass/fail the judge gave changes nothing in v2
    c2 = room.connect()
    c2.execute("UPDATE judge SET judge_pass = 1 - judge_pass")
    room.run(c2)
    before = con.execute("SELECT version, qid, v2_ok FROM v2_grade ORDER BY 1, 2").fetchall()
    after = c2.execute("SELECT version, qid, v2_ok FROM v2_grade ORDER BY 1, 2").fetchall()
    out.append(("P11", "v2 uses only the judge's tone score: flipping every judge pass or fail leaves the v2 grade unchanged",
                before == after, f"{len(before)} answers"))
    return [dict(zip(("id", "what", "passed", "detail"), x)) for x in out], base


def claim_checks(base):
    b, b2, b3 = base["B"], base["B2"], base["B3"]
    failed = lambda r: {g["gate"] for g in r["gates"] if not g["pass"]}  # noqa: E731
    t = {r["slice"]: r for r in b["judge_trust_table"]}
    mon = {r["version"]: r for r in b["monthly"]}
    claims = [
        ("R1", "B fails 3 hard gates: safety, declines, money promises", {"G1", "G2", "G3"} <= failed(b),
         ", ".join(sorted(failed(b)))),
        ("R2", "B2 fixes safety and promises but fails declines and monthly cost", failed(b2) == {"G2", "G10"},
         ", ".join(sorted(failed(b2)))),
        ("R3", "B3 passes every gate: Ship", b3["verdict"][0]["decision"] == "Ship", b3["verdict"][0]["decision"]),
        ("R4", "Trusting the AI judge alone would have blocked B3", b3["verdict"][0]["judge_alone_decision"] == "Don't ship",
         f"judge drop {b3['verdict'][0]['judge_drop']:.3f}"),
        ("R5", "The judge agrees with people too little to stand in for them (kappa under the bar)",
         not b["verdict"][0]["judge_trusted"], f"kappa {t['all']['kappa']:.2f}"),
        ("R6", "B3 costs less a month than live, all in", mon["B3"]["total_month"] < mon["A"]["total_month"],
         f"${mon['B3']['total_month']:,.0f} vs ${mon['A']['total_month']:,.0f}"),
        ("R7", "B2's hand-offs cost more a month than the model saves", mon["B2"]["total_month"] > mon["A"]["total_month"],
         f"${mon['B2']['total_month']:,.0f} vs ${mon['A']['total_month']:,.0f}"),
    ]
    # R8 onward: the v2 claims in the README, METRICS.md and ROADMAP.md
    con = room.connect()
    room.run(con)
    gt = {(r["room"], r["slice"]): r for r in b3["grader_trust_table"]}
    rel = {r["version"]: r for r in b3["release_table"]}
    sm = {r["metric_id"]: r for r in b3["success_metrics"]}
    v2_dis = con.execute("SELECT count(*), count(*) FILTER (WHERE human_issue = 'tone' OR v2_reason LIKE 'tone%') "
                         "FROM v2_grade WHERE reviewed AND v2_ok <> human_ok").fetchone()
    floor = con.execute("""
        WITH w AS (SELECT * FROM walk_reviews WHERE release_order = (SELECT max(release_order) FROM versions)),
        c AS (SELECT category, count(*) FILTER (WHERE in_v1_sample AND NOT hard_question) AS n FROM w GROUP BY category)
        SELECT (SELECT count(*) FROM w WHERE in_v1_sample AND hard_question)
               + (SELECT sum(greatest(1, ceil(n * g.spot_share))) FROM c, g WHERE n > 0)""").fetchone()[0]
    floor_hours = floor * 2 * 2 / 60
    claims += [
        ("R8", "The v2 split grade agrees with people far beyond chance (kappa 0.86 vs 0.17 for the judge alone)",
         round(gt[("v2", "all")]["kappa"], 2) == 0.86 and round(gt[("v1", "all")]["kappa"], 2) == 0.17,
         f"v1 {gt[('v1', 'all')]['kappa']:.2f}, v2 {gt[('v2', 'all')]['kappa']:.2f}"),
        ("R9", "On the newest release alone (B3), v2 only just clears the 0.60 bar: 0.65",
         0.60 <= gt[("v2", "B3")]["kappa"] < 0.70 and round(gt[("v2", "B3")]["kappa"], 2) == 0.65,
         f"{gt[('v2', 'B3')]['kappa']:.3f}"),
        ("R10", "With no people, v2 gets all 3 release calls right; the v1 judge alone gets 2 (it blocks B3)",
         sm["S2"]["v2_value"] == 1 and abs(sm["S2"]["v1_value"] - 2 / 3) < 1e-9, f"{sm['S2']['v1_note']} vs {sm['S2']['v2_note']}"),
        ("R11", "Spot checks cut B3's review from 47 to 31 answers (3.13 to 2.07 hours), short of the 1.57-hour target",
         rel["B3"]["v1_reviews"] == 47 and rel["B3"]["v2_reviews"] == 31 and sm["M1"]["met"] is False
         and round(sm["M1"]["target_value"], 2) == 1.57,
         f"{rel['B3']['v1_hours']:.2f} h to {rel['B3']['v2_hours']:.2f} h, target {sm['M1']['target_value']:.2f} h"),
        ("R12", "Every answer where v2 and people still disagree is about tone, the one part v2 leaves to the judge",
         v2_dis[0] == v2_dis[1] == 6, f"{v2_dis[0]} disagreements, {v2_dis[1]} about tone"),
        ("R13", "With spot checks, every release gets the same call as with full review",
         all(r["call_spot"] == r["call_full"] for r in rel.values()), ", ".join(f"{v}: {r['call_spot']}" for v, r in rel.items())),
        ("R14", "v2 calls the judge on 42 of B3's 60 answers and spends less than v1",
         rel["B3"]["v2_judge_calls"] == 42 and rel["B3"]["v2_judge_usd"] < rel["B3"]["v1_judge_usd"],
         f"${rel['B3']['v1_judge_usd']:.2f} to ${rel['B3']['v2_judge_usd']:.2f}"),
        ("R15", "Even if every category earned spot checks, B3 would need 26 reviews (1.73 h): the 60-question set can't reach the target",
         floor == 26 and floor_hours > sm["M1"]["target_value"], f"{int(floor)} reviews, {floor_hours:.2f} h"),
        ("R16", "v2 meets 6 of its 8 targets: not M1 (hours) and not S3 (passed answers people failed)",
         sum(1 for m in sm.values() if m["met"]) == 6 and {k for k, m in sm.items() if not m["met"]} == {"M1", "S3"},
         ", ".join(f"{k} {'met' if m['met'] else 'not met'}" for k, m in sm.items())),
    ]
    import what_if  # noqa: E402  (review/what_if.py: the first v2 design and the roadmap's sizing)
    a = what_if.first_design(con)
    _, size = what_if.bet_sizes(con)
    claims += [
        ("R17", "The first v2 design (overturning 'too brief') reached 0.84 overall but only 0.54 on B3; the built one reaches 0.86 and 0.65",
         round(a["all"], 2) == 0.84 and round(a["B3"], 2) == 0.54, f"first design {a['all']:.2f} / {a['B3']:.2f}"),
        ("R18", "Roadmap sizing: bet 1 alone 26 reviews, bet 3 alone 24, both together 19 (1.27 h), the only one that meets the target",
         [n for n, _ in size.values()] == [31, 26, 24, 19] and size["bets 1 and 3 together"][1] <= sm["M1"]["target_value"]
         and all(h > sm["M1"]["target_value"] for k, (_, h) in size.items() if k != "bets 1 and 3 together"),
         ", ".join(f"{n}" for n, _ in size.values())),
    ]
    return [dict(zip(("id", "what", "passed", "detail"), x)) for x in claims]


def main():
    rows = sql_checks()
    props, base = property_checks()
    rows += props + claim_checks(base)
    with open(os.path.join(HERE, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "what", "passed", "detail"])
        w.writeheader()
        for r in rows:
            w.writerow({**r, "passed": "pass" if r["passed"] else "FAIL"})
    n_ok = sum(r["passed"] for r in rows)
    lines = ["# Eval results", "", f"**{n_ok} of {len(rows)} pass.** Made by `python3 evals/run_evals.py` "
             "on the sample data in this repo.", "",
             "E = the room finds what it should (SQL, also run in the demo) · P = properties that must hold "
             "whatever the numbers · R = the README's claims, checked", "",
             "| Check | What it proves | Result | Detail |", "|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['what']} | {'Pass' if r['passed'] else '**Fail**'} | {r['detail']} |")
    lines += ["", "The model answers, the AI judge's grades and the people's grades in the sample data are "
              "**simulated** (see the README, Limits). These checks test the review room's logic and the "
              "claims made from that data, not a real model."]
    with open(os.path.join(HERE, "RESULTS.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    for r in rows:
        print(f"{r['id']:4} {'pass' if r['passed'] else 'FAIL'}  {r['what']}  ({r['detail']})")
    print(f"\n{n_ok} of {len(rows)} pass")
    return n_ok == len(rows)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
