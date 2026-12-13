import random
from datetime import date, datetime, time, timedelta
from pathlib import Path
from traceback import extract_tb
from unittest.mock import patch

from app import dashboard, dialer, fake_provider, reports
from app.db import connect
from app.settings import FIRST_DATE, ROOT, load_settings
from app.timeutil import utc_text
from seed.seed_data import IST


ROUTES = (
    "/api/health", "/api/meta", "/api/kpis", "/api/daily", "/api/ledger", "/api/dpd-buckets",
    "/api/leaderboard", "/api/loans", "/api/whatsapp/log", "/api/customers/LN-1001",
    "/api/dialer/call", "/api/whatsapp/send",
)


class HistoricalLog:
    def __init__(self, rng):
        self.lines = []
        self.rng = rng
        self.timestamp = ""

    def add(self, message, level="INFO"):
        self.lines.append(f"{self.timestamp} {level} {message}")

    def info(self, message, *args):
        if "duration_ms=" in message:
            args = (*args[:-1], self.rng.randint(2, 15))
        self.add(message % args)


def write_history(root=ROOT):
    settings = load_settings(root)
    rng = random.Random(42)
    log = HistoricalLog(rng)
    template = settings["whatsapp"]["reminder_template"]
    code, message = fake_provider.send(template, root / "data/provider_state.json")
    first = date.fromisoformat(FIRST_DATE)
    with connect(root / settings["app"]["db_path"]) as db:
        loan = db.execute("""
            SELECT id, phone FROM loans WHERE phone NOT IN (SELECT phone FROM dnd_list) ORDER BY id LIMIT 1
            """).fetchone()
        for offset in range(7):
            day = first + timedelta(days=offset)
            for minute in sorted(rng.sample(range(480, 1300), 145)):
                at = time(minute // 60, minute % 60)
                log.timestamp = utc_text(datetime.combine(day, at, IST))
                path = rng.choice(ROUTES)
                method, status, duration = "GET", 200, rng.randint(2, 26)
                if path == "/api/kpis":
                    dashboard.kpis(db, day, None, IST, log)
                elif path == "/api/daily":
                    dashboard.daily(db, day, 7, None, IST, log)
                elif path == "/api/dpd-buckets":
                    try:
                        reports.dpd_buckets(db, None)
                    except KeyError as error:
                        status = 500
                        log.add(f"request failed path={path}", "ERROR")
                        log.lines.append("Traceback (most recent call last):")
                        for frame in extract_tb(error.__traceback__):
                            name = Path(frame.filename).relative_to(root).as_posix()
                            log.lines.append(f'  File "{name}", line {frame.lineno}, in {frame.name}')
                            log.lines.append(f"    {frame.line}")
                        log.lines.append(f"KeyError: {error}")
                elif path == "/api/dialer/call":
                    method = "POST"
                    kind = rng.choice(("collection", "customer_callback"))
                    allowed = dialer.within_window(at, kind, settings["dialer"])
                    latency_ms = settings["dnd"]["lookup_latency_ms"]
                    dnd_ms = 0
                    reason = f"outside permitted calling hours for {kind}"
                    if allowed:
                        with patch("app.dnd_registry.sleep") as sleep:
                            dialer.is_dnd(db, loan["phone"], latency_ms)
                        dnd_ms = sleep.call_count * latency_ms
                        reason = "permitted"
                    duration += dnd_ms
                    log.add(f"dialer decision loan_id={loan['id']} call_type={kind} allowed={allowed} "
                            f"reason={reason!r} dnd_ms={dnd_ms} latency_ms={duration}")
                elif path == "/api/whatsapp/send":
                    method = "POST"
                    delivery = "failed" if code else "sent"
                    db.execute("""
                        INSERT INTO whatsapp_log (loan_id, template, status, provider_code, provider_message, created_at_utc)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """, (loan["id"], template, delivery, code, message, log.timestamp))
                    log.add(f"whatsapp response loan_id={loan['id']} template={template} provider_code={code} message={message!r}")
                log.add(f"request method={method} path={path} status={status} duration_ms={duration}")
    path = root / settings["app"]["log_path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(log.lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    write_history()
