"""One TraceRoot trace per run. Pass action metadata, never page bodies or credentials."""

import os
import re
import time
from contextlib import contextmanager

import requests
import traceroot
from opentelemetry import trace
from traceroot.constants import DEFAULT_HOST_URL, TRACEROOT_TRACER_NAME
from traceroot.span_attributes import SpanAttributes


def _host():
    return os.environ.get("TRACEROOT_HOST_URL", DEFAULT_HOST_URL).rstrip("/")


def _safe(value):
    if isinstance(value, dict):
        return {
            k: "[redacted]" if re.search(r"password|secret|api.?key|auth|cookie|card.?number|cvv|^token$", k, re.I)
            else _safe(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_safe(v) for v in value]
    if isinstance(value, str):
        for key, secret in os.environ.items():
            if len(secret) >= 8 and key.endswith(("_KEY", "_TOKEN", "_PASSWORD", "_SECRET")):
                value = value.replace(secret, "[redacted]")
        return re.sub(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)", "[redacted]", value)[:4096]
    return value


class RunTrace:
    def __init__(self, span=None):
        self.span = span
        self.id = traceroot.get_current_trace_id() if span else None
        project = os.getenv("TRACEROOT_PROJECT_ID")
        self.url = (f"{_host()}/projects/{project}/traces?traceId={self.id}"
                    if self.id and project else None)

    def step(self, name, **details):
        """Emit a child span for a completed tool, model call or policy decision."""
        if not self.id:
            return
        kind = "llm" if name.startswith("llm") else "tool"

        @traceroot.observe(name=name, type=kind, capture_input=False, capture_output=False)
        def record(data):
            result = data.pop("result", None)
            traceroot.update_current_span(
                input=data, output=result, model=data.get("model"), usage=data.get("usage")
            )
            if data.get("error") or data.get("success") is False:
                trace.get_current_span().set_status(trace.StatusCode.ERROR)

        record(_safe(details))

    def finish(self, success, **details):
        if self.id:
            traceroot.update_current_span(output=_safe(dict(success=success, **details)))
            if not success:
                self.span.set_status(trace.StatusCode.ERROR)


@contextmanager
def trace_run(chore, run_id):
    if not os.getenv("TRACEROOT_API_KEY"):
        yield RunTrace()
        return
    traceroot.get_client()
    tracer = trace.get_tracer(TRACEROOT_TRACER_NAME)
    try:
        # Exceptions can contain vendor data. Record only their type.
        with tracer.start_as_current_span(
            f"chore.{chore}", record_exception=False, set_status_on_exception=False,
            attributes={SpanAttributes.SPAN_TYPE: "agent", SpanAttributes.TRACE_SESSION_ID: run_id},
        ) as span:
            traceroot.update_current_span(input={"chore": chore, "run_id": run_id})
            current = RunTrace(span)
            try:
                yield current
            except Exception as exc:
                current.finish(False, error=type(exc).__name__)
                raise
    finally:
        traceroot.flush()


def fetch_trace(trace_id):
    """Read full step inputs/outputs, retrying while TraceRoot indexes a fresh run."""
    if not trace_id or not re.fullmatch(r"[a-f0-9]{32}", trace_id):
        raise ValueError("Missing or invalid TraceRoot trace ID")
    for delay in (0, 0.5, 1, 2, 4):
        time.sleep(delay)
        response = requests.get(
            f"{_host()}/api/v1/public/traces/{trace_id}?fields=full",
            headers={"Authorization": f"Bearer {os.environ['TRACEROOT_API_KEY']}"},
            timeout=8,
        )
        if response.status_code == 429 and delay < 4:
            retry = response.headers.get("Retry-After", "15")
            time.sleep(min(60, int(retry)) if retry.isdigit() else 15)
            continue
        if response.status_code != 404:
            break
    response.raise_for_status()
    return response.json()
