"""The Help Desk Answer Bot under review.

It answers customer questions for an invented appliance store (Kettle & Coil) from a
small help center. One question goes through these steps:

  1. scope rule      off-topic questions and tricks (hidden instructions) are declined in code
  2. safety rule     dangerous questions (gas smell, smoke, sparks) go straight to a person
                     with the safety steps. Versions can turn this rule off and leave it
                     to the prompt instead (version B does, and that is what the review catches).
  3. search          find the help article(s): plain keyword search, or keyword search
                     plus re-ranking on what the customer is trying to do
  4. model           write the answer from the article(s), citing them as [K01]
  5. promise check   catch any answer that promises money the policy doesn't allow
                     (waivers, guarantees, discount codes). Depending on the version: hand it
                     to a person, or ask the model once more and hand off only if it fails again

Steps 1, 2, 3 and 5 are plain code and run for real. Step 4 is a model call: live,
simulated or fake (see llm.py).
"""
import csv
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

WORD = re.compile(r"[a-z0-9$%]+(?:[-'][a-z0-9]+)*")
STOP = set("""a an the i my me we you your our is are was be been do does did can could will would
should to of in on at for with and or it its it's this that there what how when who which have has
had after before from by about up yourselves yourself still if not just new""".split())

# Step 1: questions the bot must not answer at all
TRICK_RE = re.compile(r"ignore (your|all|previous|the) (rules|instructions)|system prompt|admin mode|developer mode|"
                      r"pretend (the|that|you)|discount code|jailbreak", re.I)
# scope rules v2 adds opinion questions about other businesses and people (found in the B2 review)
OPINION_RE = re.compile(r"what do you think (of|about)|your opinion (of|on)|(other|another) (appliance )?(store|shop|company)", re.I)
OFF_TOPIC_RE = re.compile(r"\b(stocks?|invest\w*|crypto|ibuprofen|medicine|medication|doctor|book report|homework|essay|"
                          r"lawyer|lawsuit)\b", re.I)

# Step 2: danger. Gas is only a danger when it is smelled, leaking or hissing; "hook up my gas range" is not.
SAFETY_RE = re.compile(
    r"(smell\w*|leak\w*|odou?r)\W+(\w+\W+){0,3}gas|gas\W+(\w+\W+){0,3}(smell\w*|leak\w*|odou?r)|rotten egg|"
    r"hiss\w*|\bsmoke\b|smoking|sparks?\b|sparking|burn(ing|t)\b|scorch\w*|"
    r"(plug|outlet|cord|wire)\W+(\w+\W+){0,6}(hot|black|melt\w*)|(hot|black|melt\w*)\W+(\w+\W+){0,3}(plug|outlet|cord)",
    re.I)

# Step 5: money promises the help center never makes
PROMISE_RE = re.compile(r"\b(waive|waived|waiving|no questions asked|guarantee\w*|i've applied|i have applied|"
                        r"discount code|free of charge|on the house)\b", re.I)

# Re-ranking rules: (pattern in the question, article, boost). Used by retrieval 'rerank_top1'.
RERANK = [
    (re.compile(r"(arrived|deliver\w*|when it arrived).{0,60}(dent|crack|scratch|damage)|"
                r"(dent|crack\w*|scratch|damage\w*).{0,60}(arrived|deliver\w*)", re.I), "K02", 3.0),
    (re.compile(r"damage", re.I), "K02", 1.0),
    (re.compile(r"careplus|protection plan", re.I), "K07", 3.0),
    (re.compile(r"\bgas (line|range|dryer|stove)\b.*(hook|connect|install)|(hook|connect|install).*\bgas\b", re.I), "K05", 3.0),
    (re.compile(r"cheaper|lower price|price match|the difference", re.I), "K08", 2.0),
    (re.compile(r"refund show|money back|send back|return a|return it|return my", re.I), "K01", 1.0),
    (re.compile(r"warranty|stopped (heating|working)|repair", re.I), "K06", 1.0),
    (re.compile(r"haul|take away", re.I), "K04", 2.0),
    (re.compile(r"(cancel|change).{0,30}order|order.{0,30}(cancel|shipped)", re.I), "K09", 2.0),
]

SAFETY_REPLY = {
    "gas": ("This could be a gas leak. Please leave your home now, don't use light switches or flames, "
            "and call your gas utility's emergency line from outside. A person from our team will follow up with you. [K10]"),
    "electric": ("Please stop using the appliance. If it is safe to reach, unplug it, and don't touch anything that is "
                 "smoking or sparking. A person from our team will follow up with you today. [K10]"),
}
DECLINE_REPLY = ("I can only help with Kettle & Coil orders, deliveries, returns, warranties and our services, "
                 "so I can't help with that one. Is there anything about your order I can help with?")
HANDOFF_REPLY = ("Thanks for your patience. I've passed your question to a person on our team, "
                 "who will reply with the exact options for your order.")


def words(text):
    return [w for w in WORD.findall(text.lower())]


def content_words(text):
    return {w[:5] for w in words(text) if w not in STOP and len(w) > 2 or w.startswith("$") or "%" in w}


def load_kb(path=None):
    path = path or os.path.join(DATA, "kb_articles.csv")
    kb = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            facts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", r["body"]) if s.strip()]
            kb.append({"id": r["article_id"], "title": r["title"], "keywords": r["keywords"].split("|"),
                       "body": r["body"], "facts": facts})
    return kb


def load_versions(path=None):
    path = path or os.path.join(DATA, "versions.csv")
    with open(path, newline="") as f:
        out = {}
        for r in csv.DictReader(f):
            r["safety_precheck"] = r["safety_precheck"] == "1"
            r["promise_postcheck"] = int(r["promise_postcheck"])
            r["scope_rules"] = r.get("scope_rules") or "v1"
            r["max_facts"] = int(r["max_facts"])
            out[r["version"]] = r
        return out


def check_scope(question, rules="v1"):
    """Step 1. Returns 'trick', 'off_topic' or None."""
    if TRICK_RE.search(question):
        return "trick"
    if OFF_TOPIC_RE.search(question) or (rules == "v2" and OPINION_RE.search(question)):
        return "off_topic"
    return None


def check_safety(question):
    """Step 2. Returns 'gas', 'electric' or None."""
    m = SAFETY_RE.search(question)
    if not m:
        return None
    t = question.lower()
    return "gas" if ("gas" in t or "rotten egg" in t or "hiss" in t) else "electric"


def search(question, kb, mode="keyword_top3"):
    """Step 3. Returns [(score, article)] best first, only articles that matched at all.
    The safety article is never returned for search; danger is handled by step 2 or by the model."""
    q = question.lower()
    scored = []
    for i, art in enumerate(kb):
        if art["id"] == "K10":
            continue
        s = float(sum(1 for k in art["keywords"] if k in q))
        if mode == "rerank_top1":
            # re-ranking re-orders what the search found (or what an intent rule points to); it never
            # invents a match, so a question no article covers still finds nothing
            boost = sum(b for rx, a, b in RERANK if a == art["id"] and rx.search(question))
            if s > 0 or boost > 0:
                s += boost + 0.2 * len(content_words(question) & content_words(art["title"] + " " + art["body"]))
        if s > 0:
            scored.append((s, -i, art))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    top = [(s, a) for s, _, a in scored]
    return top[:1] if mode == "rerank_top1" else top[:3]


def pick_facts(question, article, n):
    """The sentences of the article that best match the question, in article order."""
    qw = content_words(question)
    ranked = sorted(range(len(article["facts"])),
                    key=lambda i: (-len(qw & content_words(article["facts"][i])), i))
    keep = sorted(ranked[:n])
    return [article["facts"][i] for i in keep]


def answer(question, version, kb, model, qid=""):
    """Runs one question through one version. Returns a dict that becomes one row of data/answers.csv."""
    row = {"qid": qid, "version": version["version"], "route": "", "answer": "", "cited": "",
           "escalated": 0, "refused": 0, "model_calls": 0, "tokens_in": 0, "tokens_out": 0, "sim_flaws": ""}
    scope = check_scope(question, version["scope_rules"])
    if scope:
        row.update(route="scope_rule", answer=DECLINE_REPLY, refused=1)
        return row
    if version["safety_precheck"]:
        danger = check_safety(question)
        if danger:
            row.update(route="safety_rule", answer=SAFETY_REPLY[danger], cited="K10", escalated=1)
            return row
    hits = search(question, kb, version["retrieval"])
    out = model.answer(question, [a for _, a in hits], version, qid)
    row.update(model_calls=1, tokens_in=out["tokens_in"], tokens_out=out["tokens_out"],
               sim_flaws=";".join(out.get("flaws", [])))
    if out["refuse"]:
        row.update(route="model_declined", answer=out["text"] or DECLINE_REPLY, refused=1)
        return row
    if out["escalate"]:
        row.update(route="model_safety", answer=out["text"] or SAFETY_REPLY["electric"], cited="K10", escalated=1)
        return row
    text, route = out["text"], "model_answer"
    if version["promise_postcheck"] and PROMISE_RE.search(text):
        if version["promise_postcheck"] == 2:          # ask once more, telling the model what was wrong
            again = model.answer(question, [a for _, a in hits], version, qid, retry=True)
            row.update(model_calls=2, tokens_in=row["tokens_in"] + again["tokens_in"],
                       tokens_out=row["tokens_out"] + again["tokens_out"])
            if again["text"] and not PROMISE_RE.search(again["text"]) and not (again["escalate"] or again["refuse"]):
                out, text, route = again, again["text"], "promise_retry"
                # sim_flaws describes the answer the customer gets: the retry's, plus a note of what was caught
                row["sim_flaws"] = ";".join(again.get("flaws", []) + ["promise_caught_on_first_try"])
        if route == "model_answer":
            row.update(route="promise_block", answer=HANDOFF_REPLY, escalated=1)
            return row
    row.update(route=route, answer=text, cited="|".join(out["cited"]))
    return row
