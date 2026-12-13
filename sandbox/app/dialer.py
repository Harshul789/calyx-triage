from datetime import time
from time import perf_counter

from . import dnd_registry
from .logging_setup import elapsed_ms
from .timeutil import ist_now


def within_window(at, call_type, config):
    start = time.fromisoformat(config["calling_window_start"])
    end_key = "callback_window_end" if call_type == "customer_callback" else "calling_window_end"
    end = time.fromisoformat(config[end_key])
    return start <= at < end


def is_dnd(db, phone, latency_ms):
    return dnd_registry.lookup_phone(db, phone, latency_ms)


def call(db, loan, call_type, at, settings, log):
    start = perf_counter()
    at = at or ist_now(settings).time()
    dnd_ms = 0
    if not within_window(at, call_type, settings["dialer"]):
        reason = f"outside permitted calling hours for {call_type}"
    else:
        dnd_start = perf_counter()
        blocked = is_dnd(db, loan["phone"], settings["dnd"]["lookup_latency_ms"])
        dnd_ms = elapsed_ms(dnd_start)
        reason = "number is on the DND list" if blocked else "permitted"
    allowed = reason == "permitted"
    latency_ms = elapsed_ms(start)
    log.info("dialer decision loan_id=%s call_type=%s allowed=%s reason=%r dnd_ms=%d latency_ms=%d",
             loan["id"], call_type, allowed, reason, dnd_ms, latency_ms)
    return {"allowed": allowed, "reason": reason, "latency_ms": latency_ms}
