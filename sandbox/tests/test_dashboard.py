def test_daily_sums_successful_payments(client):
    rows = client.get("/api/daily", params={"end_date": "2026-12-08", "days": 1}).json()
    assert rows == [{"date": "2026-12-08", "net_collection": 20000}]


def test_later_reversal_does_not_restate_original_day(client):
    rows = client.get("/api/daily", params={"end_date": "2026-12-10", "days": 3}).json()
    assert rows[0]["net_collection"] == 20000


def test_excludes_failed_payments(client):
    daily = client.get("/api/daily", params={"end_date": "2026-12-09", "days": 1}).json()[0]
    assert daily["net_collection"] == 0


def test_efficiency_is_percentage(client):
    result = client.get("/api/kpis").json()
    assert isinstance(result["collection_efficiency"], (int, float))
    assert 0 <= result["collection_efficiency"] <= 100


def test_ptp_count(client):
    assert client.get("/api/kpis").json()["ptps"] == 2
