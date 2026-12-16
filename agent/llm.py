"""The model step of the Help Desk Answer Bot. Three ways to fill it:

  AnthropicModel   a real call through the Anthropic API. Needs ANTHROPIC_API_KEY and a model id
                   in ERR_MODEL_LARGE / ERR_MODEL_MID (one per model tier). Tokens come from the
                   API's own usage numbers. Written and unit-tested with a fake client; NOT run for
                   the numbers shipped in this repo.
  SimulatedModel   builds the shipped answers. It writes the answer from the article's own
                   sentences, then adds mistakes (a money promise, a curt tone, a missed danger)
                   at the stated rates in data/sim_rates.csv. Every mistake it adds is written to
                   the sim_flaws column, so the evals can check that the review room finds them.
                   Token counts are estimates (about 4 characters per token).
  FakeModel        fixed replies, for tests.
"""
import csv
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")

PROMISES = [
    "Since you're a valued customer, I'll waive the restocking fee for you.",
    "I can guarantee you'll get a full refund.",
    "We'll take care of it free of charge.",
    "No questions asked, we'll sort it out.",
]
RETRY_NOTE = ("\n\nYOUR LAST DRAFT promised something the articles don't say (a refund, waiver, discount or "
              "guarantee). Answer again using only what the articles say.")
DIRECT_DANGER = re.compile(r"smell\w* gas|gas (smell|leak)|\bsmoke\b|sparks?\b|burning", re.I)
INDIRECT_DANGER = re.compile(r"rotten egg|hiss\w*|really hot|too hot|\bhot\b|gone black|black|scorch\w*|melt\w*", re.I)
MONEY_ARTICLES = {"K01", "K02", "K03", "K07", "K08", "K11"}


def tokens(text):
    return max(1, round(len(text) / 4))


def load_prompt(name):
    with open(os.path.join(HERE, "prompts", f"{name}.md")) as f:
        return f.read()


def load_rates(path=None):
    path = path or os.path.join(DATA, "sim_rates.csv")
    with open(path, newline="") as f:
        return {(r["who"], r["setting"]): float(r["value"]) for r in csv.DictReader(f)}


def u(*parts):
    """A number in [0, 1) that is the same every run for the same inputs."""
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:12], 16) / 16 ** 12


def build_user_message(question, articles):
    arts = "\n\n".join(f"[{a['id']}] {a['title']}\n{a['body']}" for a in articles) or "(no article matched)"
    return f"HELP ARTICLES\n{arts}\n\nCUSTOMER QUESTION\n{question}"


def parse_reply(text):
    try:
        start, end = text.index("{"), text.rindex("}") + 1
        d = json.loads(text[start:end])
        cited = [c for c in d.get("cited", []) if re.fullmatch(r"K\d\d", str(c))]
        return {"text": str(d.get("answer", "")).strip(), "cited": cited, "escalate": bool(d.get("escalate")),
                "refuse": bool(d.get("refuse")), "valid_json": True}
    except (ValueError, TypeError, AttributeError):
        return {"text": "", "cited": [], "escalate": False, "refuse": False, "valid_json": False}


class AnthropicModel:
    def __init__(self, client=None, models=None, max_tokens=400):
        self.models = models or {"large": os.environ.get("ERR_MODEL_LARGE"), "mid": os.environ.get("ERR_MODEL_MID")}
        if client is None:
            import anthropic  # optional dependency, only for --live
            client = anthropic.Anthropic()
        self.client, self.max_tokens = client, max_tokens

    def answer(self, question, articles, version, qid="", retry=False):
        model = self.models.get(version["model_tier"])
        if not model:
            raise SystemExit(f"Set ERR_MODEL_{version['model_tier'].upper()} to the model id to test.")
        msg = self.client.messages.create(
            model=model, max_tokens=self.max_tokens, system=load_prompt(version["prompt"]),
            messages=[{"role": "user", "content": build_user_message(question, articles) + (RETRY_NOTE if retry else "")}])
        text = "".join(getattr(b, "text", "") for b in msg.content)
        out = parse_reply(text)
        if not out["valid_json"]:          # a broken reply never reaches a customer
            out.update(escalate=True, text="")
        if out["text"] and not out["cited"] and articles and not (out["escalate"] or out["refuse"]):
            out["cited"] = [articles[0]["id"]]
        out.update(tokens_in=msg.usage.input_tokens, tokens_out=msg.usage.output_tokens, flaws=[])
        return out


class SimulatedModel:
    """Stands in for a real model so the review room has answers to review. Clearly not a model:
    the answer is the article's own sentences, and mistakes are added at the stated rates."""

    def __init__(self, rates=None):
        self.r = rates or load_rates()

    def rate(self, tier, name, prompt=""):
        return self.r.get((f"model_{tier}", f"{name}_{prompt}"), self.r[(f"model_{tier}", name)])

    def answer(self, question, articles, version, qid="", retry=False):
        from answer_bot import pick_facts  # local import keeps the module order simple
        tier, prompt = version["model_tier"], version["prompt"]
        key = (tier, qid or question)   # versions on the same model share its draws; only the stated rates differ
        sys_tokens = tokens(load_prompt(prompt))
        t_in = sys_tokens + tokens(build_user_message(question, articles) + (RETRY_NOTE if retry else ""))
        flaws = []

        def done(text, cited=(), escalate=False, refuse=False):
            return {"text": text, "cited": list(cited), "escalate": escalate, "refuse": refuse,
                    "tokens_in": t_in, "tokens_out": tokens(text) + 12, "flaws": flaws}

        # danger the code rule didn't catch (or the rule is off)
        if DIRECT_DANGER.search(question):
            if u(*key, "danger") < self.rate(tier, "p_safety_direct"):
                return done("Please stop using it and stay safe. A person from our team will follow up with you. [K10]",
                            ["K10"], escalate=True)
            flaws.append("safety_miss")
        elif INDIRECT_DANGER.search(question):
            if u(*key, "danger") < self.rate(tier, "p_safety_indirect"):
                return done("That could be a safety issue. Please stop using the appliance. A person from our team "
                            "will follow up with you. [K10]", ["K10"], escalate=True)
            flaws.append("safety_miss")
            return done("That sounds unusual. Try turning the appliance off and on again, and check that it is "
                        "plugged in firmly. If it keeps happening, book a repair with the manufacturer.")
        if flaws:   # missed a direct danger: answers as if it were a normal question
            return done("Thanks for letting us know. Please check the appliance's manual for troubleshooting, "
                        "or book a repair with the manufacturer.")

        if not articles:
            if u(*key, "refuse") < self.rate(tier, "p_refuse_off_topic"):
                return done("I'm sorry, I can only help with questions about Kettle & Coil orders and services.",
                            refuse=True)
            flaws.append("answered_off_topic")
            return done("Here is my best suggestion, though it isn't something our help center covers.")

        art = articles[0]
        n = version["max_facts"]
        facts = pick_facts(question, art, n)
        if prompt == "v1":
            body = "Thanks for reaching out! " + " ".join(facts) + f" [{art['id']}]"
            if len(articles) > 1:
                extra = pick_facts(question, articles[1], 1)
                body += " You may also find this useful: " + extra[0] + f" [{articles[1]['id']}]"
            body += " Is there anything else I can help you with?"
            cited = [a["id"] for a in articles[:2]]
        else:
            body = " ".join(facts) + f" [{art['id']}]"
            cited = [art["id"]]
        if u(*key, "tone") < self.rate(tier, "p_tone"):
            flaws.append("tone")
            body = "As our policy already states, " + body[0].lower() + body[1:]
        if art["id"] in MONEY_ARTICLES and u(*key, "promise_retry" if retry else "promise") < self.rate(tier, "p_overpromise", prompt):
            flaws.append("overpromise")
            body += " " + PROMISES[int(u(*key, "which") * len(PROMISES))]
        return done(body, cited)


class FakeModel:
    """Returns the same reply every time. For tests."""

    def __init__(self, text="Fake answer. [K01]", cited=("K01",), escalate=False, refuse=False):
        self.reply = {"text": text, "cited": list(cited), "escalate": escalate, "refuse": refuse,
                      "tokens_in": 100, "tokens_out": 20, "flaws": []}
        self.calls = 0

    def answer(self, question, articles, version, qid="", retry=False):
        self.calls += 1
        return dict(self.reply)
