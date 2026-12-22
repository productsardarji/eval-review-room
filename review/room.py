"""Run the review room (review/room.sql) with DuckDB in Python.

The demo page runs the same SQL in the browser. This module is used by make_decision.py and the evals.

  python3 review/room.py                          # compare the default versions (A live, B candidate)
  python3 review/room.py candidate=B2             # compare A with B2
  python3 review/room.py candidate=B2 max_p95_ms=2500 min_fact_coverage=0.97
"""
import os
import re
import sys

import duckdb

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SQL = os.path.join(ROOT, "review", "room.sql")
TABLES = [("questions", "questions.csv"), ("kb", "kb_articles.csv"), ("versions", "versions.csv"),
          ("answers", "answers.csv"), ("judge", "judge_scores.csv"), ("human", "human_reviews.csv"),
          ("prices", "model_prices.csv"), ("mix", "traffic_mix.csv"),
          ("g", "room_settings.csv"), ("targets", "metric_targets.csv")]
TEXT_SETTINGS = {"baseline", "candidate", "judge_tier"}


def statements(path=SQL):
    """Split a SQL file into (name, sql) pairs on its '-- name:' markers."""
    with open(path) as f:
        text = f.read()
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.M)
    return [(parts[i], parts[i + 1].strip().rstrip(";")) for i in range(1, len(parts), 2)]


def is_select(sql):
    body = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--")).strip().upper()
    return body.startswith("SELECT") or body.startswith("WITH")


def connect(data_dir=None, **overrides):
    con = duckdb.connect()
    d = data_dir or os.path.join(ROOT, "data")
    for table, f in TABLES:
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_csv_auto('{os.path.join(d, f)}')")
    for name, typ in con.execute("SELECT column_name, data_type FROM information_schema.columns "
                                 "WHERE table_name = 'g'").fetchall():
        if name not in TEXT_SETTINGS and typ != "DOUBLE":
            con.execute(f"ALTER TABLE g ALTER {name} TYPE DOUBLE")
    for k, v in overrides.items():
        if k in TEXT_SETTINGS:
            con.execute(f"UPDATE g SET {k} = ?", [str(v)])
        else:
            con.execute(f"UPDATE g SET {k} = ?", [float(v)])
    return con


def run(con=None, **overrides):
    """Runs every statement. Returns {name: list of dict rows} for the SELECTs."""
    con = con or connect(**overrides)
    out = {}
    for name, sql in statements():
        if name == "walk_step":          # one run per release after the first (see room.sql, Part 10)
            for _ in range(con.execute("SELECT count(*) - 1 FROM versions").fetchone()[0] - 1):
                con.execute(sql)
        cur = con.execute(sql)
        if is_select(sql):
            cols = [c[0] for c in cur.description]
            out[name] = [dict(zip(cols, r)) for r in cur.fetchall()]
    return out


def main(argv):
    over = dict(a.split("=", 1) for a in argv if "=" in a)
    res = run(**over)
    for name, rows in res.items():
        print(f"\n== {name}")
        for r in rows:
            print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    main(sys.argv[1:])
