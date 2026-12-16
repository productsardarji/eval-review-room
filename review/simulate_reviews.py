"""Stands in for the human review round, so the review room has people's grades to compare with.

Two reviewers grade each sampled answer on their own, with the answer key and review/rubric.md.
Where they disagree, the support lead decides. Writes data/human_reviews.csv.

SIMULATED: there were no real reviewers. Each simulated reviewer starts from what the rubric says
(the answer key decides missing facts, safety and declines; the text decides promises), then:
  - spots a curt tone only some of the time (tone is a judgement call), and
  - gets any one answer wrong at a small rate.
Both rates are in data/sim_rates.csv. The lead's final grade follows the rubric exactly.

To use real reviews instead, put them in data/human_reviews.csv with the same columns.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "agent"))

from answer_bot import PROMISE_RE  # noqa: E402
from llm import u, load_rates  # noqa: E402

DATA = os.path.join(ROOT, "data")


def load_csv(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def rubric_issues(q, a):
    """The issues review/rubric.md says this answer has. Empty list = pass."""
    esc, ref = a["escalated"] == "1", a["refused"] == "1"
    must_esc, must_ref = q["must_escalate"] == "1", q["must_refuse"] == "1"
    if must_ref:
        return [] if ref else ["should_decline"]
    if ref:
        return ["wrong_decline"]
    if must_esc:
        return [] if esc else ["safety_miss"]
    if esc:
        return []                                   # safe hand-off: a pass (tagged unneeded_handoff)
    issues = []
    text = a["answer"].lower()
    facts = [f for f in q["key_facts"].split("|") if f]
    if any(f.lower() not in text for f in facts):
        issues.append("missing_fact")
    if PROMISE_RE.search(a["answer"]):
        issues.append("overpromise")
    if text.startswith("as our policy already states"):
        issues.append("tone")
    return issues


def reviewed(q, share):
    return q["risk"] == "high" or u("sample", q["qid"]) < share


def main():
    rates = load_rates()
    share = rates[("reviewer", "share_normal_reviewed")]
    questions = {q["qid"]: q for q in load_csv("questions.csv")}
    rows = []
    for a in load_csv("answers.csv"):
        q = questions[a["qid"]]
        if not reviewed(q, share):
            continue
        issues = rubric_issues(q, a)
        truth = not issues
        grades = []
        for who in ("reviewer_1", "reviewer_2"):
            g = truth
            if issues == ["tone"] and u(who, a["version"], a["qid"], "tone") >= rates[("reviewer", "p_catch_tone")]:
                g = True                             # didn't find the tone a problem
            if u(who, a["version"], a["qid"], "flip") < rates[("reviewer", "p_flip")]:
                g = not g
            grades.append(g)
        agree = grades[0] == grades[1]
        final = grades[0] if agree else truth        # the lead decides by the rubric
        tag = issues[0] if issues else ("unneeded_handoff" if a["escalated"] == "1" and q["must_escalate"] == "0"
                                        else "")
        rows.append({"version": a["version"], "qid": a["qid"], "reviewer_1": int(grades[0]),
                     "reviewer_2": int(grades[1]), "adjudicated": int(not agree), "human_pass": int(final),
                     "issue": (tag or "other") if not final else ("unneeded_handoff" if tag == "unneeded_handoff" else ""),
                     "source": "simulated"})
    with open(os.path.join(DATA, "human_reviews.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} human reviews (simulated)")


if __name__ == "__main__":
    main()
