"""Check local receipts against TraceRoot using your own project's API key."""

import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from dotenv import load_dotenv

from tracing import fetch_trace


def event(span):
    data = json.loads(span["input"] or "{}")
    data.pop("session_id", None)  # Private Notte ID never goes into a public receipt.
    if span["output"] is not None:
        data["result"] = span["output"]
    return dict(name=span["name"], **data)


def counts(events):
    # The API can reorder steps sharing the same millisecond.
    return Counter(json.dumps(item, sort_keys=True) for item in events)


def check_run(run):
    trace = fetch_trace(run["trace_id"])
    expected = {key: run[key] for key in ("success", "steps", "seconds", "error")}
    if (trace["trace_url"] != run["trace"] or trace["session_id"] != run["id"]
            or trace["name"] != "chore." + run["chore"]
            or json.loads(trace["output"]) != expected):
        raise ValueError(f"Run summary differs for {run['id']}")
    children = (event(span) for span in trace["spans"] if span["parent_span_id"])
    if counts(children) != counts(run["events"]):
        raise ValueError(f"Audit events differ for {run['id']}")
    return len(trace["spans"])


def verify(data, project_id):
    def belongs(url):
        return urlsplit(url or "").path == f"/projects/{project_id}/traces"

    runs = [run for run in data["runs"] if belongs(run.get("trace"))]
    if not runs:
        raise ValueError("No receipts for this TraceRoot project. Run pilot.py first.")
    if len({r["trace_id"] for r in runs}) != len(runs):
        raise ValueError("Duplicate chore trace IDs")
    with ThreadPoolExecutor(max_workers=4) as pool:
        spans = sum(pool.map(check_run, runs))
    print(f"{len(runs)} chore traces matched, {spans} spans. "
          f"Skipped {len(data['runs']) - len(runs)} receipts outside this project.")

    repair = data.get("repair", {})
    if belongs(repair.get("trace")):
        trace_id = parse_qs(urlsplit(repair["trace"]).query)["traceId"][0]
        trace = fetch_trace(trace_id)
        llm, = [span for span in trace["spans"] if span["span_kind"] == "LLM"]
        answer = json.loads(llm["output"])
        if (trace["session_id"] != repair["baseline"]
                or answer["candidates"] != repair["candidates"]
                or answer["diagnosis"][:250] != repair["diagnosis"]):
            raise ValueError("Diagnosis or proposed candidates differ")
        print(f"Diagnosis and candidates matched, {len(trace['spans'])} additional spans.")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    load_dotenv(root / ".env")
    verify(json.loads((root / "docs/data.json").read_text()), os.environ["TRACEROOT_PROJECT_ID"])
