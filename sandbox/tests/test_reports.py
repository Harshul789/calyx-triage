def test_dpd_counts(client):
    rows = client.get("/api/dpd-buckets").json()
    assert [row["count"] for row in rows] == [1, 1, 0, 0]


def test_talk_time_formats_minutes_over_59(client):
    rows = client.get("/api/leaderboard").json()
    assert next(row["talk_time"] for row in rows if row["name"] == "Aditi Rao") == "75:00"
