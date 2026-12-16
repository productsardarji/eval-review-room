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
