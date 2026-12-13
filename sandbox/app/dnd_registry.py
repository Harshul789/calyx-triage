from time import sleep


def lookup_phone(db, phone, latency_ms):
    sleep(latency_ms / 1000)
    return db.execute("SELECT 1 FROM dnd_list WHERE phone = ?", (phone,)).fetchone() is not None


def row_ids(db, latency_ms):
    sleep(latency_ms / 1000)
    return [row["id"] for row in db.execute("SELECT id FROM dnd_list ORDER BY id")]


def phone_by_id(db, row_id, latency_ms):
    sleep(latency_ms / 1000)
    return db.execute("SELECT phone FROM dnd_list WHERE id = ?", (row_id,)).fetchone()["phone"]
