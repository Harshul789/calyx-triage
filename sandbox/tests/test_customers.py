def test_phone_mask(client):
    row = client.get("/api/customers/L1").json()
    assert row["phone"] == "******4321"
