from datetime import UTC, datetime
from decimal import Decimal, ROUND_UP
import json
from time import perf_counter

from .replay import request_data


def usd_to_nanos(value):
    return None if value is None else int(Decimal(value) * 1_000_000_000)


def token_cost(input_tokens, output_tokens, rates):
    amount = 1000 * (input_tokens * Decimal(rates["input"]) + output_tokens * Decimal(rates["output"]))
    return int(amount.to_integral_value(rounding=ROUND_UP))


class ModelRequestError(RuntimeError):
    def __init__(self, reason, call_id, transient):
        super().__init__(f"Model request failed ({reason}).")
        self.call_id = call_id
        self.transient = transient


class Metered:
    def __init__(self, client, store, settings):
        self.client, self.store, self.settings = client, store, settings
        self.pricing = settings.pricing

    def rates(self, model):
        today = datetime.now(UTC).date().isoformat()
        for rate in self.pricing["models"].get(model, []):
            if today <= rate.get("through", "9999"):
                return rate
        return self.pricing["reserve"]

    def generate(self, request, *, phase, case_id=None, run_id=None):
        reserve = 0
        global_cap = usd_to_nanos(self.settings.global_cap_usd)
        case_cap = usd_to_nanos(self.settings.case_cap_usd)
        if self.client.billable and (global_cap is not None or (case_id and case_cap is not None)):
            encoded = json.dumps(request_data(request), ensure_ascii=False, default=str).encode()
            # Text bytes plus headroom for provider formatting and tool overhead.
            if request.max_output_tokens is None:
                raise ValueError("A capped Gemini request needs an output token allowance.")
            reserve = token_cost(len(encoded) + 2048, request.max_output_tokens, self.pricing["reserve"])
        call_id = self.store.reserve_call(
            run_id=run_id, case_id=case_id, phase=phase, model=self.settings.model, amount=reserve,
            global_cap=global_cap, case_cap=case_cap,
        )
        start = perf_counter()
        try:
            reply = self.client.generate(request)
        except Exception as error:
            name = type(error).__name__
            code = getattr(error, "code", None)
            reason = f"{name} HTTP {code}" if isinstance(code, int) else name
            self.store.finish_call(call_id, status="error", latency=round((perf_counter() - start) * 1000),
                                   error=reason)
            transient = (
                isinstance(code, int) and (code in (408, 429) or 500 <= code < 600)
            ) or name in ("ConnectError", "ConnectTimeout", "ReadTimeout", "RemoteProtocolError")
            raise ModelRequestError(reason, call_id, transient) from None
        cost = (token_cost(reply.input_tokens, reply.output_tokens, self.rates(reply.model))
                if self.client.billable and not reply.replayed else 0)
        unknown_usage = bool(reserve and reply.input_tokens == 0)
        self.store.finish_call(call_id, status="ok", latency=round((perf_counter() - start) * 1000),
                               reply=reply, cost=cost, retain_hold=unknown_usage)
        return reply, cost, call_id
