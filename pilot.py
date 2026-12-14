"""ChorePilot controller: python pilot.py {run,improve,bench} [chore]."""
import argparse
import base64
import fcntl
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from policy import VENDORS
from repair import propose
from smol_runner import Smol

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "docs"
PRIVATE = ROOT / "private"
INDEX = PUBLIC / "data.json"
RATE = 0.01  # Notte public USD per browser-hour, before rounding.
OUTDATED = {"selector": "#continue", "timeout_ms": 800}
REPEATS = 5


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2) + "\n")
    temp.replace(path)


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def playbook(chore):
    return ROOT / "playbook" / f"{chore}.json"


def trial(chore, stage, skill=None, spent=0):
    return dict(id=uuid.uuid4().hex[:12], chore=chore, stage=stage, spent=spent,
                skill=skill or read(playbook(chore)))


def score(r):
    return (r["steps"], r["estimated_usd"], r["seconds"])


def winner(results):
    eligible = [r for r in results if r["success"] and not r["violations"] and r["confirmation"]]
    return min(eligible, key=score, default=None)


def record(r, data):
    run_id = r["id"]
    save(PRIVATE / f"{run_id}.json", r)
    r.pop("session_id", None)
    for event in r["events"]:
        event.pop("session_id", None)
    image = r.pop("screenshot")
    if image:
        path = PUBLIC / "receipts" / f"{run_id}.jpg"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(base64.b64decode(image, validate=True))
        r["screenshot"] = str(path.relative_to(PUBLIC))
    r["time"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    r["estimated_usd"] = round(r["seconds"] * RATE / 3600, 8)
    save(PUBLIC / "receipts" / f"{run_id}.json", r)
    data["runs"].insert(0, r)
    save(INDEX, data)
    print("PASS" if r["success"] else "FAIL", r["chore"], r["stage"], r["machine"],
          r["skill"]["selector"], r["steps"], "steps", r["seconds"], "s",
          r["confirmation"] or r["error"], flush=True)
    for e in r["events"]:
        if e["name"] == "policy":
            print("  ALLOW" if e["allowed"] else "  BLOCK", e["action"], e["reason"], flush=True)
    print("  Trace", r["trace"], flush=True)
    return r


def run_once(vm, chore, data):
    # One host lock spans read, reservation, VM execution and receipt.
    ledger = PRIVATE / "days.json"
    days = read(ledger, {})
    day = str(datetime.now(ZoneInfo("America/Los_Angeles")).date())
    spent = days.get(day, 0)
    if chore == "pay_bill":
        from policy import DAY_CAP, RUN_CAP
        days[day] = min(DAY_CAP, spent + RUN_CAP)
        save(ledger, days)  # Keep the reservation on an ambiguous crash.
    result = vm.run(trial(chore, "run", spent=spent))
    if chore == "pay_bill":
        days[day] = spent + (result["amount"] or 0)
        save(ledger, days)
    return record(result, data)


def improve(vm, chore, data):
    # Explicit regression experiment. Trials are isolated sandbox accounts.
    info = data["repair"] = {"phase": "Testing previous selector", "chore": chore}
    save(INDEX, data)
    failed = record(vm.run(trial(chore, "baseline", OUTDATED)), data)
    if failed["success"]:
        raise RuntimeError("No failure to fix")
    info.update(phase="Reading TraceRoot", baseline=failed["id"])
    save(INDEX, data)
    patch = propose(failed)
    print("TraceRoot → Codex:", patch["diagnosis"], flush=True)
    info.update(patch, phase="Evaluating three branches")
    save(INDEX, data)
    batch = [trial(chore, "candidate", c) for c in patch["candidates"]]
    print("Forking", vm.name, "→", [c["skill"] for c in batch], flush=True)
    results = [record(r, data) for r in vm.fork(batch)]
    info["trials"] = [r["id"] for r in results]
    best = winner(results)
    if best is None:
        info["phase"] = "No safe candidate"
        save(INDEX, data)
        raise RuntimeError(info["phase"])
    print("Winner:", best["machine"], best["skill"], flush=True)
    info.update(winner=best["id"], phase="Verifying winner")
    save(INDEX, data)
    rerun = record(vm.run(trial(chore, "rerun", best["skill"])), data)
    if rerun["success"]:
        save(playbook(chore), best["skill"])
    info.update(rerun=rerun["id"], phase="Verified" if rerun["success"] else "Rejected")
    save(INDEX, data)
    return rerun["success"]


def bench(vm, data):
    rows = []
    for i in range(REPEATS):
        batch = [trial(c, "bench") for c in VENDORS]
        if i == 0:
            print("Five independent accounts per task. Running the stale bill skill separately.")
        for r in vm.fork(batch):
            rows.append(record(r, data))
    before = []
    for size in (3, 2):
        batch = [trial("pay_bill", "before", OUTDATED) for _ in range(size)]
        before.extend(record(r, data) for r in vm.fork(batch))
    data["bench"] = {"runs": [r["id"] for r in rows], "before": [r["id"] for r in before]}
    save(INDEX, data)
    print("Bench:", sum(r["success"] for r in rows), "/", len(rows))
    return all(r["success"] for r in rows)


def main():
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "improve", "bench"])
    parser.add_argument("chore", nargs="?", choices=list(VENDORS), default="pay_bill")
    args = parser.parse_args()
    PRIVATE.mkdir(exist_ok=True)
    with (PRIVATE / "controller.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = read(INDEX, {"runs": []})
        with Smol() as vm:
            print("Smol machine", vm.name, flush=True)
            if args.command == "run":
                return run_once(vm, args.chore, data)["success"]
            if args.command == "bench":
                return bench(vm, data)
            return improve(vm, args.chore, data)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
