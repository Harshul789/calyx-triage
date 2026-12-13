from .timeutil import day_bounds


LEDGER_ROWS = """
WITH entries AS (
    SELECT 'payment' AS kind, p.id AS entry_id, p.loan_id, p.amount, p.paid_at_utc AS timestamp,
           p.channel AS description FROM payments p WHERE p.status = 'success'
    UNION ALL
    SELECT 'reversal', r.id, p.loan_id, -r.amount, r.reversed_at_utc, r.reason
    FROM reversals r JOIN payments p ON p.id = r.payment_id
), filtered AS (
    SELECT e.*, l.customer_name FROM entries e JOIN loans l ON l.id = e.loan_id
    JOIN branches b ON b.id = l.branch_id
    WHERE e.timestamp >= ? AND e.timestamp < ? AND (? IS NULL OR b.name = ?)
      AND (instr(lower(l.customer_name), lower(?)) > 0 OR instr(lower(l.id), lower(?)) > 0)
)
"""


def ledger(db, day, page, page_size, query, branch, zone):
    params = (*day_bounds(day, day, zone), branch, branch, query, query)
    totals = db.execute(LEDGER_ROWS + """
        SELECT COUNT(*) AS total_rows, COALESCE(SUM(amount), 0) AS net_total FROM filtered
        """, params).fetchone()
    offset = (page - 1) * page_size
    rows = db.execute(LEDGER_ROWS + """
        SELECT * FROM filtered ORDER BY timestamp, kind, entry_id LIMIT ? OFFSET ?
        """, (*params, page_size, offset)).fetchall()
    return {**dict(totals), "rows": [dict(row) for row in rows], "page": page, "page_size": page_size}
