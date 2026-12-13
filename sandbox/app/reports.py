from .timeutil import day_bounds


def dpd_buckets(db, branch):
    loans = db.execute("""
        SELECT l.dpd, l.outstanding_amount, l.agent_id, a.name AS agent_name
        FROM loans l JOIN branches b ON b.id = l.branch_id LEFT JOIN agents a ON a.id = l.agent_id
        WHERE l.status = 'active' AND (? IS NULL OR b.name = ?)
        """, (branch, branch)).fetchall()
    buckets = [{"bucket": label, "count": 0, "outstanding": 0, "agents": set()}
               for label in ("0–30", "31–60", "61–90", "90+")]
    for loan in loans:
        index = sum(loan["dpd"] > ceiling for ceiling in (30, 60, 90))
        bucket = buckets[index]
        bucket["count"] += 1
        bucket["outstanding"] += loan["outstanding_amount"]
        bucket["agents"].add(loan["agent_name"] or "Unassigned")
    return [{**bucket, "agents": sorted(bucket["agents"])} for bucket in buckets]


def leaderboard(db, day, zone):
    bounds = day_bounds(day, day, zone)
    rows = db.execute("""
        WITH calls AS (
            SELECT agent_id, COUNT(*) AS calls, SUM(duration_sec) AS talk_time_sec
            FROM call_attempts WHERE started_at_utc >= ? AND started_at_utc < ? GROUP BY agent_id
        ), collections AS (
            SELECT l.agent_id, SUM(p.amount) AS collected FROM payments p JOIN loans l ON l.id = p.loan_id
            WHERE p.status = 'success' AND p.paid_at_utc >= ? AND p.paid_at_utc < ? GROUP BY l.agent_id
        )
        SELECT a.name, COALESCE(c.calls, 0) AS calls, COALESCE(c.talk_time_sec, 0) AS talk_time_sec,
               COALESCE(p.collected, 0) AS collected
        FROM agents a LEFT JOIN calls c ON c.agent_id = a.id LEFT JOIN collections p ON p.agent_id = a.id
        WHERE a.active = 1 ORDER BY a.name
        """, (*bounds, *bounds))
    result = []
    for row in rows:
        minutes, seconds = divmod(row["talk_time_sec"], 60)
        result.append({**dict(row), "talk_time": f"{minutes}:{seconds:02d}"})
    return result
