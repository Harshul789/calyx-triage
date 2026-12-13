import json
import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.db import connect, initialise
from app.settings import FIRST_DATE, ROOT, load_settings
from app.timeutil import utc_text


BRANCHES = [(1, "Hyderabad"), (2, "Pune"), (3, "Chennai")]
AGENTS = [(1, "Aditi Rao", 1, 1), (2, "Vikram Reddy", 1, 1), (3, "Neha Sharma", 1, 1),
          (4, "Sameer Patil", 2, 1), (5, "Isha Kulkarni", 2, 1), (6, "Karthik Iyer", 3, 1),
          (7, "Meera Kumar", 3, 1), (8, "Rohan Shah", 2, 0)]
FIRST_NAMES = ("Ananya", "Ravi", "Priya", "Arjun", "Lakshmi", "Farhan", "Divya", "Suresh", "Nisha", "Vivek")
LAST_NAMES = ("Rao", "Desai", "Iyer", "Kulkarni", "Reddy", "Menon")
CHANNELS = ("upi", "netbanking", "cash", "nach")
OUTCOMES = ("connected", "no_answer", "ptp", "refused", "wrong_number")
IST = ZoneInfo("Asia/Kolkata")


def stamp(day, minute):
    return utc_text(datetime.combine(day, time(minute // 60, minute % 60), IST))


def seed(root=ROOT):
    rng = random.Random(42)
    path = root / load_settings(root)["app"]["db_path"]
    initialise(path)
    dates = [date.fromisoformat(FIRST_DATE) + timedelta(days=i) for i in range(7)]
    loans = []
    for index in range(60):
        branch = index % 3 + 1
        agents = [agent[0] for agent in AGENTS if agent[2] == branch and agent[3]]
        principal = rng.randrange(100, 1001) * 500
        closed = index in (11, 25, 53)
        unassigned = index in (18, 34)
        dpd = 0 if closed else rng.randint(31 if unassigned else 0, 125)
        full_name = f"{FIRST_NAMES[index % 10]} {LAST_NAMES[index // 10]}"
        loans.append((f"LN-{1001 + index}", full_name, str(8100054301 + index), branch,
                      None if unassigned else rng.choice(agents), principal,
                      0 if closed else principal - rng.randrange(0, 21) * 500,
                      round(principal / 18), rng.randint(1, 28), dpd, "closed" if closed else "active"))
    active_loans = [loan for loan in loans if loan[-1] == "active"]
    dnd = [loans[index][2] for index in (4, 14, 29, 39, 54)]
    dnd.extend(str(8200102300 + index) for index in range(75))
    rng.shuffle(dnd)

    payments = []
    calls = []
    for day in dates:
        for _ in range(rng.randint(30, 50)):
            loan = rng.choice(active_loans)
            amount = 1000 + 50 * int(481 * rng.random() ** 3)
            payments.append((loan[0], amount, "failed" if rng.random() < .05 else "success",
                             stamp(day, rng.randint(540, 1200)), rng.choice(CHANNELS)))
        for agent, _, branch, active in AGENTS:
            if not active:
                continue
            candidates = [loan for loan in active_loans if loan[3] == branch]
            if day == dates[-1] and agent <= 4:
                durations = {1: [470], 2: [545], 3: [750], 4: [900, 900, 900, 10]}[agent]
                durations += [0] * (8 - len(durations))
            else:
                durations = [rng.randint(0, 900) for _ in range(8)]
            for duration in durations:
                call_type = "customer_callback" if rng.random() < .1 else "collection"
                last_minute = 1259 if call_type == "customer_callback" else 1139
                calls.append((agent, rng.choice(candidates)[0], stamp(day, rng.randint(480, last_minute)),
                              duration, rng.choice(OUTCOMES), call_type))

    early_amounts = (12500, 8000, 15750, 4200, 9300, 6250)
    for loan, minute, amount in zip(active_loans, (15, 61, 106, 183, 245, 310), early_amounts):
        payments.append((loan[0], amount, "success", stamp(dates[-1], minute), "upi"))
    earlier_payment = len(payments) + 1
    payments.append((loans[0][0], 20000, "success", stamp(dates[4], 720), "netbanking"))
    same_day_payment = len(payments) + 1
    payments.append((loans[1][0], 5000, "success", stamp(dates[-1], 600), "upi"))
    reversals = [(earlier_payment, 20000, stamp(dates[-1], 660), "cheque bounce"),
                 (same_day_payment, 5000, stamp(dates[-1], 900), "duplicate debit")]

    with connect(path) as db:
        db.executemany("INSERT INTO branches VALUES (?, ?)", BRANCHES)
        db.executemany("INSERT INTO agents VALUES (?, ?, ?, ?)", AGENTS)
        db.executemany("INSERT INTO loans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", loans)
        db.executemany("INSERT INTO dnd_list (phone) VALUES (?)", [(phone,) for phone in dnd])
        db.executemany("INSERT INTO payments (loan_id, amount, status, paid_at_utc, channel) VALUES (?, ?, ?, ?, ?)", payments)
        db.executemany("INSERT INTO reversals (payment_id, amount, reversed_at_utc, reason) VALUES (?, ?, ?, ?)", reversals)
        db.executemany("""
            INSERT INTO call_attempts (agent_id, loan_id, started_at_utc, duration_sec, outcome, call_type)
            VALUES (?, ?, ?, ?, ?, ?)
            """, calls)
    state = {"approved_templates": ["payment_reminder_v3", "otp_v1"]}
    (path.parent / "provider_state.json").write_text(json.dumps(state) + "\n", encoding="utf-8")


if __name__ == "__main__":
    seed()
