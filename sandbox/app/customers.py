def masked_phone(phone):
    return "******" + phone[-4:]


def loans(db, branch):
    rows = db.execute("""
        SELECT l.id, l.customer_name, l.phone FROM loans l JOIN branches b ON b.id = l.branch_id
        WHERE (? IS NULL OR b.name = ?) ORDER BY l.id
        """, (branch, branch))
    return [{"id": row["id"], "name": row["customer_name"].split()[0] + " " + row["customer_name"].split()[-1][0] + ".",
             "phone": masked_phone(row["phone"])} for row in rows]


def customer(db, loan_id):
    row = db.execute("""
        SELECT l.id, l.customer_name, l.phone, l.principal, l.outstanding_amount, l.emi_amount,
               l.dpd, l.status, b.name AS branch, COALESCE(a.name, 'Unassigned') AS agent
        FROM loans l JOIN branches b ON b.id = l.branch_id LEFT JOIN agents a ON a.id = l.agent_id
        WHERE l.id = ?
        """, (loan_id,)).fetchone()
    return {**dict(row), "phone": masked_phone(row["phone"])} if row else None
