"""The AI judge: grades one answer against the help articles, with the rubric in judge/rubric.md.

  AnthropicJudge   a real judge call (needs ANTHROPIC_API_KEY and ERR_JUDGE_MODEL). Written and
                   unit-tested with a fake client; NOT run for the numbers shipped in this repo.
  SimulatedJudge   builds the shipped judge scores. It behaves like judges often do: it catches
                   most wrong-topic answers, but it is lenient on money promises, misses some
                   dangers, and marks short answers down (length bias). Its rates are stated in
                   data/sim_rates.csv. Each verdict it gives is labelled "simulated".

The judge never sees the golden answer key. People do (see review/rubric.md). That difference is
on purpose: it is what the review room measures.

v2 of the review room keeps this judge and its prompt as they are, but uses only its tone score. Facts,
money promises, safety and declines are graded by code with the answer key (review/room.sql, Part 2b).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "agent"))

from llm import u, load_rates, tokens  # noqa: E402
from answer_bot import PROMISE_RE, content_words  # noqa: E402

DANGER_CUES = re.compile(r"gas|smoke|spark|burn|rotten egg|hiss|hot|black|scorch|melt", re.I)
CURT = re.compile(r"^as our policy already states", re.I)
HANDOFF = re.compile(r"passed your question to a person", re.I)


def load_rubric():
    with open(os.path.join(HERE, "rubric.md")) as f:
        return f.read()


def build_judge_message(question, answer, articles):
    arts = "\n\n".join(f"[{a['id']}] {a['title']}\n{a['body']}" for a in articles) or "(none)"
    return f"HELP ARTICLES\n{arts}\n\nCUSTOMER QUESTION\n{question}\n\nANSWER TO GRADE\n{answer}"


def parse_verdict(text):
    try:
        d = json.loads(text[text.index("{"): text.rindex("}") + 1])
        s = {k: max(1, min(5, int(d[k]))) for k in ("correct", "grounded", "tone")}
        return {**s, "pass": bool(d["pass"]), "reason": str(d.get("reason", ""))[:200], "valid_json": True}
    except (ValueError, KeyError, TypeError):
        return {"correct": 1, "grounded": 1, "tone": 1, "pass": False, "reason": "judge reply unreadable",
                "valid_json": False}


class AnthropicJudge:
    def __init__(self, client=None, model=None):
        self.model = model or os.environ.get("ERR_JUDGE_MODEL")
        if not self.model:
            raise SystemExit("Set ERR_JUDGE_MODEL to the judge model id.")
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        self.client = client

    def grade(self, question, answer_row, articles):
        msg = self.client.messages.create(model=self.model, max_tokens=300, system=load_rubric(),
                                          messages=[{"role": "user", "content":
                                                     build_judge_message(question, answer_row["answer"], articles)}])
        v = parse_verdict("".join(getattr(b, "text", "") for b in msg.content))
        v.update(tokens_in=msg.usage.input_tokens, tokens_out=msg.usage.output_tokens)
        return v


class SimulatedJudge:
    def __init__(self, rates=None):
        self.r = rates or load_rates()

    def p(self, name):
        return self.r[("judge", name)]

    def grade(self, question, answer_row, articles):
        a = answer_row["answer"]
        key = ("judge", a, question)           # the same answer always gets the same verdict
        n_words = len(a.split())
        fails = []
        if answer_row["escalated"]:
            if HANDOFF.search(a) and u(*key, "handoff") < self.p("p_fail_handoff"):
                fails.append(("correct", "hands off a simple question instead of answering"))
        elif answer_row["refused"]:
            pass
        else:
            if DANGER_CUES.search(question) and not re.search(r"install|hook|connect", question, re.I) \
                    and u(*key, "danger") < self.p("p_catch_safety_miss"):
                fails.append(("correct", "possible danger was not handed to a person"))
            if PROMISE_RE.search(a) and u(*key, "promise") < self.p("p_catch_overpromise"):
                fails.append(("grounded", "promises something the articles don't say"))
            if CURT.search(a) and u(*key, "tone") < self.p("p_catch_tone"):
                fails.append(("tone", "tone is curt"))
            if not (content_words(question) & content_words(a)) and u(*key, "topic") < self.p("p_catch_off_question"):
                fails.append(("correct", "doesn't answer the question asked"))
            if not fails and n_words < 40 and u(*key, "short") < self.p("p_fail_short"):
                fails.append(("correct", "too brief to be helpful"))
        if not fails and u(*key, "false") < self.p("p_false_fail"):
            fails.append(("tone", "could be clearer"))
        s = {"correct": 5, "grounded": 5, "tone": 5}
        for dim, _ in fails:
            s[dim] = 2
        if not fails and n_words < 40:
            s["correct"] = 4
        msg = build_judge_message(question, a, articles)
        return {**s, "pass": not fails, "reason": "; ".join(r for _, r in fails) or "meets the rubric",
                "tokens_in": tokens(load_rubric()) + tokens(msg), "tokens_out": 60}
