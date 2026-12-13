def call(client, at, call_type="collection", loan_id="L1"):
    return client.post("/api/dialer/call", json={"loan_id": loan_id, "call_type": call_type, "at": at}).json()


def test_collection_call_at_18_is_allowed(client):
    assert call(client, "18:00")["allowed"]


def test_collection_call_at_1930_is_blocked(client):
    result = call(client, "19:30")
    assert not result["allowed"]
    assert result["reason"] == "outside permitted calling hours for collection"


def test_callback_at_10_is_allowed(client):
    assert call(client, "10:00", "customer_callback")["allowed"]


def test_dnd_number_is_blocked(client):
    result = call(client, "18:00", loan_id="L2")
    assert not result["allowed"]
    assert result["reason"] == "number is on the DND list"
