# Proposed: an MCP server for the review room

**Status: proposed, not built.** This is a design for letting an AI assistant (Claude or another MCP client) read eval results and help run a review, without letting it change the rules it is judged by.

## Why

The slow part of a release review is not running evals. It is pulling the scorecard, finding the answers the AI judge and people disagree on, and writing up the call. An assistant can do that legwork. What it must not do is move a gate, delete a bad run, or record a ship decision on its own.

## Tools

| Tool | Who can call it | What it does |
|---|---|---|
| `list_eval_runs` | anyone | Lists runs: versions, date, golden set, how many answers people reviewed |
| `get_scorecard` | anyone | One version's scorecard and gate results against live (the SQL in `review/room.sql`) |
| `get_disagreements` | anyone | Answers where the AI judge and people disagree, side by side with the answer key |
| `explain_gate` | anyone | What a gate measures, its limit, who owns the limit, and why it is hard or soft |
| `submit_human_review` | **people only** | Records one reviewer's pass or fail and issue tag on one answer |
| `record_decision` | **people only** | Records the ship or no-ship call with the PM's and engineer's names |

The full input and output shapes are in [`tools.json`](tools.json).

## What is left out on purpose

- **No tool edits a gate or its limit.** Limits live in `data/room_settings.csv` and change through a reviewed pull request, so a change has an owner and a reason.
- **No tool deletes or re-runs a past result.** A run that looks bad stays on the record next to the run that fixed it.
- **No tool lets the assistant grade answers as if it were a person.** `submit_human_review` and `record_decision` check that the caller is a signed-in person, not a model. An assistant can draft a decision memo (`review/make_decision.py` does the same thing) but a person records it.
- **Read tools return the answer key only to people.** The AI judge never sees the key, so the server keeps that split.

## How an assistant would use it

1. "How did B3 do against live?" → `get_scorecard(candidate="B3")`
2. "Show me where the judge and people disagree on money questions" → `get_disagreements(candidate="B3", category="returns")`
3. The assistant drafts the memo. The PM and engineer read it, then one of them calls `record_decision`.

## Open questions

- Should `get_disagreements` show reviewer names, or only reviewer 1 and reviewer 2? (Proposed: numbers only.)
- How long are runs kept? (Proposed: forever for runs that led to a ship call.)
