def test_page_one_order(client):
    result = client.get("/api/ledger", params={"page_size": 2}).json()
    assert [(row["kind"], row["amount"]) for row in result["rows"]] == [("reversal", -20000), ("payment", 3000)]


def test_ledger_totals_include_reversals(client):
    result = client.get("/api/ledger").json()
    assert result["total_rows"] == 3
    assert result["net_total"] == -12000


def test_ledger_search_by_customer(client):
    result = client.get("/api/ledger", params={"q": "ananya"}).json()
    assert [row["loan_id"] for row in result["rows"]] == ["L1", "L1"]
