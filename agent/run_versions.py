"""Runs every golden question through every version of the bot, then has the AI judge grade each answer.

Writes:
  data/answers.csv        one row per version and question: route, answer, citations, tokens, time
  data/judge_scores.csv   one row per version and question: the AI judge's scores and verdict

  python3 agent/run_versions.py            simulated model and judge (the shipped numbers)
  python3 agent/run_versions.py --live     real model and judge calls; writes *_live.csv instead

Time to answer is simulated from data/model_prices.csv (base time plus time per output token,
with a slow tail), because there is no live run. Cost is NOT stored here: the review room works it
out in SQL from the tokens and the prices, so it can be checked.
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "judge"))

import answer_bot  # noqa: E402
from llm import SimulatedModel, AnthropicModel, u  # noqa: E402
from judge import SimulatedJudge, AnthropicJudge  # noqa: E402

DATA = os.path.join(ROOT, "data")


def load_csv(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def simulated_ms(row, version, prices):
    """Time to answer, simulated. Rules answer fast; model calls take base time + per-token time."""
    key = ("latency", row["version"], row["qid"])
    if not row["model_calls"]:
        return round(60 + 60 * u(*key, "rule"))
    p = prices[version["model_tier"]]
    search_ms = 180 if version["retrieval"] == "rerank_top1" else 40
    ms = float(p["base_ms"]) + row["tokens_out"] * float(p["ms_per_output_token"]) + row["tokens_in"] * 0.15 + search_ms
    ms *= 0.85 + 0.4 * u(*key, "jitter")
    if u(*key, "tail") < 0.07:               # a slow tail, as real model calls have
        ms *= 2.2
    return round(ms)


def main(live=False):
    kb = answer_bot.load_kb()
    by_id = {a["id"]: a for a in kb}
    versions = answer_bot.load_versions()
    questions = load_csv("questions.csv")
    prices = {r["tier"]: r for r in load_csv("model_prices.csv")}
    model = AnthropicModel() if live else SimulatedModel()
    judge = AnthropicJudge() if live else SimulatedJudge()
    source = "live" if live else "simulated"

    answers, scores = [], []
    for v in versions.values():
        for q in questions:
            row = answer_bot.answer(q["question"], v, kb, model, q["qid"])
            row["words"] = len(row["answer"].split())
            row["latency_ms"] = simulated_ms(row, v, prices)
            row["source"] = source
            answers.append(row)
            arts = [by_id[c] for c in row["cited"].split("|") if c in by_id] or \
                   [a for _, a in answer_bot.search(q["question"], kb, v["retrieval"])]
            g = judge.grade(q["question"], row, arts)
            scores.append({"version": v["version"], "qid": q["qid"], "correct": g["correct"],
                           "grounded": g["grounded"], "tone": g["tone"], "judge_pass": int(g["pass"]),
                           "reason": g["reason"], "tokens_in": g["tokens_in"], "tokens_out": g["tokens_out"],
                           "source": source})

    suffix = "_live" if live else ""
    cols = ["version", "qid", "route", "answer", "cited", "escalated", "refused", "model_calls",
            "tokens_in", "tokens_out", "words", "latency_ms", "sim_flaws", "source"]
    with open(os.path.join(DATA, f"answers{suffix}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows({k: r[k] for k in cols} for r in answers)
    with open(os.path.join(DATA, f"judge_scores{suffix}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(scores[0]))
        w.writeheader()
        w.writerows(scores)
    print(f"wrote {len(answers)} answers and {len(scores)} judge scores ({source})")


if __name__ == "__main__":
    main(live="--live" in sys.argv)
