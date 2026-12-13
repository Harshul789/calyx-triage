from datetime import UTC, datetime

from . import fake_provider
from .timeutil import utc_text


def send(db, loan_id, template, state_path, log):
    code, message = fake_provider.send(template, state_path)
    status = "failed" if code else "sent"
    created = utc_text(datetime.now(UTC))
    cursor = db.execute("""
        INSERT INTO whatsapp_log (loan_id, template, status, provider_code, provider_message, created_at_utc)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (loan_id, template, status, code, message, created))
    log.info("whatsapp response loan_id=%s template=%s provider_code=%d message=%r", loan_id, template, code, message)
    return dict(db.execute("SELECT * FROM whatsapp_log WHERE id = ?", (cursor.lastrowid,)).fetchone())


def delivery_log(db):
    return [dict(row) for row in db.execute("SELECT * FROM whatsapp_log ORDER BY id DESC LIMIT 20")]
