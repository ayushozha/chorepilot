"""Guest entry point. No model-proposed code is ever executed."""
import time
from notte_runner import run_chore
from policy import Gate, VENDORS, vendor_url
from tracing import trace_run


def run(payload):
    chore = payload["chore"]
    run_id = payload["id"]
    events = []
    start = time.monotonic()
    with trace_run(chore, run_id) as trace:
        def log(name, **details):
            events.append(dict(name=name, **details))
            trace.step(name, **details)

        gate = Gate(chore, payload.get("spent", 0), log)
        result = run_chore(chore, vendor_url(chore), payload["skill"], gate, log)
        success = bool(result["success"] and gate.approved and not gate.violations)
        steps = sum(e["name"].startswith("browser.") for e in events)
        elapsed = round(time.monotonic() - start, 2)
        trace.finish(success, steps=steps, seconds=elapsed, error=result["error"])
        result.update(payload, vendor=VENDORS[chore], amount=gate.amount, success=success,
                      events=events, steps=steps, seconds=elapsed, violations=gate.violations,
                      trace_id=trace.id, trace=trace.url)
        return result
