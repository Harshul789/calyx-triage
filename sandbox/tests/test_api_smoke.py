def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_index_contains_sections(client):
    response = client.get("/")
    assert response.status_code == 200
    for section in ("kpis", "daily", "dialer", "whatsapp", "dpd", "leaderboard", "ledger", "customer-drawer"):
        assert f'id="{section}"' in response.text


def test_meta(client):
    result = client.get("/api/meta").json()
    assert result["branches"] == ["Hyderabad", "Pune", "Chennai"]
    assert result["default_date"] == "2026-12-10"
