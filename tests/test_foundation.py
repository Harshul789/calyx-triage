from dataclasses import replace

import pytest

from backend.config import ROOT, Settings
from backend.llm.client import Reply, Request
from backend.llm.cost import Metered, token_cost
from backend.llm.fake import fake_ping
from backend.llm.replay import Replay
from backend.memory.store import BudgetExceeded, Store


def test_schema_and_cost(tmp_path):
    store = Store(tmp_path / "triage.db")
    store.initialise()
    with store.connect() as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert token_cost(1000, 2000, {"input": "0.75", "output": "3.75"}) == 8250000


@pytest.mark.parametrize("limit", ["global_cap_usd", "case_cap_usd"])
def test_spend_cap_prevents_model_request(tmp_path, limit):
    store = Store(tmp_path / "triage.db")
    store.initialise()
    settings = replace(Settings(ROOT, None), **{limit: "0.001"})
    client = fake_ping()
    client.billable = True
    with pytest.raises(BudgetExceeded):
        Metered(client, store, settings).generate(Request("", [], [], 20), phase="intake", case_id="c1")
    assert not client.requests
    assert store.cost()["calls"] == 0


def test_fake_call_is_recorded_free_and_can_replay(tmp_path):
    store = Store(tmp_path / "triage.db")
    store.initialise()
    settings = Settings(ROOT, None)
    request = Request("test", [{"role": "user", "text": "ping"}], [], 20)
    record = Metered(Replay(tmp_path / "replay", fake_ping()), store, settings)
    response, charge, _ = record.generate(request, phase="test")
    assert response.calls[0].name == "echo" and charge == 0
    replay = Metered(Replay(tmp_path / "replay"), store, settings)
    response, charge, call_id = replay.generate(request, phase="test")
    assert response.replayed and charge == 0
    with store.connect() as conn:
        assert conn.execute("SELECT replayed FROM llm_calls WHERE id=?", (call_id,)).fetchone()[0] == 1


def test_uncapped_call_still_records_actual_usage(tmp_path):
    class Provider:
        billable = True

        def generate(self, request):
            assert request.max_output_tokens is None
            return Reply("gemini", input_tokens=100, output_tokens=20)

    store = Store(tmp_path / "triage.db")
    store.initialise()
    settings = Settings(ROOT, None)
    _, charge, _ = Metered(Provider(), store, settings).generate(
        Request("", [], [], None), phase="intake"
    )
    assert charge > 0
    assert store.cost()["cost_nanos"] == charge
    assert store.cost()["reserved_nanos"] == 0
