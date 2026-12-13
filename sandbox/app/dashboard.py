from datetime import timedelta
from time import perf_counter

from .logging_setup import elapsed_ms
from .timeutil import day_bounds


def payment_sums(db, start, end, branch, zone, log):
    timer = perf_counter()
    bounds = day_bounds(start, end, zone)
    rows = db.execute("""
        SELECT date(p.paid_at_utc, '+330 minutes') AS day, SUM(p.amount) AS total, COUNT(*) AS count
        FROM payments p JOIN loans l ON l.id = p.loan_id JOIN branches b ON b.id = l.branch_id
        WHERE p.status = 'success' AND p.paid_at_utc >= ? AND p.paid_at_utc < ?
          AND (? IS NULL OR b.name = ?)
        GROUP BY day
        """, (*bounds, branch, branch)).fetchall()
    log.info("dashboard daily_totals range_start=%s range_end=%s rows=%d duration_ms=%d",
             *bounds, sum(row["count"] for row in rows), elapsed_ms(timer))
    return {row["day"]: row["total"] for row in rows}


def reversal_sums(db, start, end, branch, zone, log):
    timer = perf_counter()
    bounds = day_bounds(start, end, zone)
    rows = db.execute("""
        SELECT date(r.reversed_at_utc, '+330 minutes') AS day, SUM(r.amount) AS total, COUNT(*) AS count
        FROM reversals r JOIN payments p ON p.id = r.payment_id
        JOIN loans l ON l.id = p.loan_id JOIN branches b ON b.id = l.branch_id
        WHERE r.reversed_at_utc >= ? AND r.reversed_at_utc < ? AND (? IS NULL OR b.name = ?)
        GROUP BY day
        """, (*bounds, branch, branch)).fetchall()
    log.info("dashboard reversals range_start=%s range_end=%s rows=%d duration_ms=%d",
             *bounds, sum(row["count"] for row in rows), elapsed_ms(timer))
    return {row["day"]: row["total"] for row in rows}


def net_collections(db, start, end, branch, zone, log):
    payments = payment_sums(db, start, end, branch, zone, log)
    reversals = reversal_sums(db, start, end, branch, zone, log)
    return {day: payments.get(day, 0) - reversals.get(day, 0) for day in payments.keys() | reversals.keys()}


def daily(db, end, days, branch, zone, log):
    start = end - timedelta(days=days - 1)
    totals = net_collections(db, start, end, branch, zone, log)
    dates = [(start + timedelta(days=offset)).isoformat() for offset in range(days)]
    return [{"date": day, "net_collection": totals.get(day, 0)} for day in dates]


def collection_efficiency(db, day, branch, zone, log):
    month_total = sum(net_collections(db, day.replace(day=1), day, branch, zone, log).values())
    due = db.execute("""
        SELECT COALESCE(SUM(l.emi_amount), 0) FROM loans l JOIN branches b ON b.id = l.branch_id
        WHERE l.status = 'active' AND l.emi_due_day <= ? AND (? IS NULL OR b.name = ?)
        """, (day.day, branch, branch)).fetchone()[0]
    return round(100 * month_total / due, 2) if due else 0


def kpis(db, day, branch, zone, log):
    net = net_collections(db, day, day, branch, zone, log)
    calls = db.execute("""
        SELECT COUNT(CASE WHEN c.outcome = 'ptp' THEN 1 END) AS ptps,
               COUNT(DISTINCT CASE WHEN a.active = 1 THEN a.id END) AS active_agents
        FROM call_attempts c JOIN agents a ON a.id = c.agent_id JOIN branches b ON b.id = a.branch_id
        WHERE c.started_at_utc >= ? AND c.started_at_utc < ? AND (? IS NULL OR b.name = ?)
        """, (*day_bounds(day, day, zone), branch, branch)).fetchone()
    return {"today_collection": net.get(day.isoformat(), 0),
            "collection_efficiency": collection_efficiency(db, day, branch, zone, log), **dict(calls)}
