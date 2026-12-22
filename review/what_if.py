"""Two what-ifs behind the write-up, computed from the same tables as the room (nothing here changes the data).

  python3 review/what_if.py

1. The design tried first for v2, and why it was dropped. It kept the v1 judge's pass or fail and overturned a
   "too brief" fail whenever code showed every required fact was present. It lifted agreement, but it reads the
   judge's free-text reason (brittle: a reworded reason breaks it) and on B3 alone it stayed under the bar.
2. Sizing the roadmap's first three bets against the main metric (people-hours for the newest release).
   These are projections: they assume the categories would earn trust, which is exactly what the bets test.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import room  # noqa: E402


def kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pa, pb = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else None


def first_design(con):
    """v2a: the v1 judge's verdict, with code overriding it (and 'too brief' overturned when the facts are there)."""
    rows = con.execute("""
        SELECT version, human_ok::INT,
               (CASE WHEN NOT k_hard_rules OR NOT k_fair_decline OR NOT k_facts THEN false
                     WHEN NOT model_written THEN true
                     WHEN NOT judge_ok AND judge_reason = 'too brief to be helpful' THEN true
                     ELSE judge_ok END)::INT
        FROM v2_grade WHERE reviewed""").fetchall()
    out = {"all": kappa([(a, b) for _, b, a in rows])}
    for v in sorted({r[0] for r in rows}):
        out[v] = kappa([(a, b) for ver, b, a in rows if ver == v])
    return out


def bet_sizes(con):
    """People's reviews for the newest release if the first roadmap bets came true."""
    newest, share, minutes = con.execute(
        "SELECT (SELECT version FROM versions ORDER BY release_order DESC LIMIT 1), spot_share, review_minutes FROM g").fetchone()
    cats = con.execute("""
        SELECT category, count(*) FILTER (WHERE in_v1_sample AND NOT hard_question) AS n,
               count(*) FILTER (WHERE in_v1_sample AND hard_question) AS h,
               count(*) FILTER (WHERE people_review AND NOT hard_question) AS now_n
        FROM walk_reviews WHERE version = ? GROUP BY category""", [newest]).fetchall()
    spot = lambda n, s: max(1, math.ceil(n * s)) if n else 0  # noqa: E731
    hard_all = sum(h for _, _, h, _ in cats)
    hard_half = sum(spot(h, 0.5) for _, _, h, _ in cats)
    now_soft = sum(x for *_, x in cats)
    all_trusted_soft = sum(spot(n, share) for _, n, _, _ in cats)
    sizes = {"today (v2)": hard_all + now_soft,
             "bet 1: tone fixed, every category earns spot checks": hard_all + all_trusted_soft,
             "bet 3: hard-gate questions spot-checked at 50%": hard_half + now_soft,
             "bets 1 and 3 together": hard_half + all_trusted_soft}
    return newest, {k: (n, n * 2 * minutes / 60) for k, n in sizes.items()}


def main():
    con = room.connect()
    r = room.run(con)
    gt = {(t["room"], t["slice"]): t["kappa"] for t in r["grader_trust_table"]}
    a = first_design(con)
    print("Kappa with people          all releases   newest (B3)")
    print(f"  v1 judge alone            {gt[('v1', 'all')]:.2f}           {gt[('v1', 'B3')]:.2f}")
    print(f"  v2a, first design         {a['all']:.2f}           {a['B3']:.2f}")
    print(f"  v2, split grade (built)   {gt[('v2', 'all')]:.2f}           {gt[('v2', 'B3')]:.2f}")
    newest, sizes = bet_sizes(con)
    target = next(m for m in r["success_metrics"] if m["metric_id"] == "M1")["target_value"]
    print(f"\nPeople's reviews for {newest} (target {target:.2f} h):")
    for k, (n, h) in sizes.items():
        print(f"  {k:55} {n:3d} reviews  {h:.2f} h  {'meets' if h <= target + 1e-9 else 'misses'} the target")


if __name__ == "__main__":
    main()
