"""Opt-in live integration check. Run python test_smol.py with sponsor keys configured."""
import os
import time
from pathlib import Path


def run(name):
    """This function runs in Linux, with the same transport as the chore worker."""
    from urllib.request import Request, urlopen
    from tracing import trace_run

    started = time.time()
    for key in ("NOTTE_API_KEY", "TRACEROOT_API_KEY"):
        assert os.environ[key].startswith("SMOL_PLACEHOLDER")
    assert "SMOL_CLOUD_TOKEN" not in os.environ
    marker = Path("/workspace/marker")
    before = marker.read_text() if marker.exists() else None
    marker.write_text(name)
    with trace_run("smol_healthcheck", f"check-{name}-{time.time_ns()}") as trace:
        request = Request("https://api.notte.cc/usage", headers={
            "Authorization": "Bearer " + os.environ["NOTTE_API_KEY"]
        })
        with urlopen(request, timeout=15) as response:
            assert response.status == 200
            trace.step("notte.usage", result=response.status)
        trace.finish(True)
    return dict(start=started, end=time.time(), trace=trace.id, before=before,
                after=marker.read_text())


if __name__ == "__main__":
    import smol_runner
    from tracing import fetch_trace

    smol_runner.SOURCES = ("tracing.py",)
    with smol_runner.Smol() as vm:
        vm._machine("cp", Path(__file__), f"{vm.name}:/workspace/worker.py")
        source = vm.run("source")
        names = ["one", "two", "three"]
        trials = vm.fork(names)
        for name, result in zip(names, trials):
            assert result["before"] == "source" and result["after"] == name
            assert result["parent_machine"] == source["machine"]
        assert vm._machine("exec", "--name", vm.name, "--", "cat", "/workspace/marker") == "source"
        assert max(r["start"] for r in trials) < min(r["end"] for r in trials)
        print("PASS: 3 overlapping Linux branches, isolated writes, placeholder API keys")
    traces = {r["trace"] for r in [source, *trials]}
    assert len(traces) == 4
    os.environ["TRACEROOT_API_KEY"] = vm.env["TRACEROOT_API_KEY"]
    for trace_id in traces:
        assert fetch_trace(trace_id)
    print("PASS: 4 Notte API checks and 4 distinct TraceRoot traces retrieved")
