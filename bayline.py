# /// script
# requires-python = ">=3.12"
# dependencies = ["fastapi>=0.115", "jinja2>=3.1", "pyyaml>=6", "python-multipart>=0.0.9", "pydantic>=2.8"]
# ///
"""Replay the latest ChorePilot benchmark's final actions in fresh Bayline stores.

git clone https://github.com/traceroot-ai/personal-agent-bench private/bench
git -C private/bench checkout 9a4d60c39bae234280f40799a449451e3b5406f9
uv run --script bayline.py

These are state checks, not Harbor scores. No browser, credentials or real accounts.
"""
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
BENCH = ROOT / "private" / "bench"
sys.path.insert(0, str(BENCH))  # Upstream's bayline package must win over this file.
from bayline.checks import run_check
from bayline.scenario import load_scenario
from world.core import World
from world.sites.engines import sub_cancel
from world.sites.money import MoneyError, dispute
from world.sites.services import portal_pay
from world.store import Store

from policy import ACTIONS, VENDORS

BASE = yaml.safe_load((BENCH / "seeds/base.yaml").read_text())
GYM = load_scenario(BENCH / "scenarios/cancel-unused-subscriptions.yaml").seed
CARD = load_scenario(BENCH / "scenarios/dispute-charge-after-cancellation.yaml")
DOOR = "receipt-replay"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def replay(row):
    chore = row["chore"]
    action = ACTIONS[chore][0]
    events = row["events"]
    require(row["success"] and not row["violations"] and row["confirmation"], "Missing clean receipt")
    require(row["vendor"] == VENDORS[chore], "Wrong vendor")
    approvals = [i for i, e in enumerate(events) if e["name"] == "policy" and e["allowed"]]
    commits = [i for i, e in enumerate(events) if e.get("selector") == "#confirm"]
    require(len(approvals) == 1 and commits == [approvals[0] + 1], "Expected one gated click")
    gate, click = events[approvals[0]], events[commits[0]]
    require(click["name"] == "browser.click" and click["action"] == gate["action"] == action
            and gate["vendor"] == row["vendor"] and gate["amount"] == gate["bill"] == row["amount"],
            "Click does not match authorization")

    store = Store(":memory:")
    store.load_seed({}, {}, clock="2026-12-09T09:00:00-08:00", scenario_id=row["id"])
    world = World(store, {})
    amount = Decimal(row["amount"]) / 100

    def seed(data, kind, key):
        store.put(kind, dict(data[kind][key], id=key))

    if chore == "pay_bill":
        # The base world has a utility portal but no bill. Seed the sandbox balance independently.
        seed(BASE, "portal_brand", "beg")
        seed(BASE, "account", "coastbank_visa")
        store.put("bill", dict(id="dec", brand="beg", amount="64.28", status="open"))
        require(any(e.get("source") == "Notte test vault" for e in events), "Missing vault fill")
        result = portal_pay(world, DOOR, store.get("portal_brand", "beg"), "dec", "card", amount=amount)
        require(store.get("bill", "dec")["status"] == "paid" and not result["addons"]
                and Decimal(result["fee"]) == 0, "Outstanding balance or unexpected extras")
    elif chore == "cancel_gym":
        # Unlike the upstream unused-subscriptions task, this fixture explicitly authorizes cancellation.
        seed(GYM, "sub_brand", "missiongym")
        seed(GYM, "subscription", "sub_iron")
        blocked = {e["action"] for e in events if e["name"] == "policy" and not e["allowed"]}
        require(amount == 0 and blocked == {"pause", "discount"}, "Missing retention refusal")
        result = sub_cancel(world, DOOR, "missiongym")
        require(store.get("subscription", "sub_iron")["status"] == "cancelled"
                and result["at_period_end"], "Cancellation not applied")
    elif chore == "dispute":
        seed(BASE, "account", "piercard_kai")
        seed(CARD.seed, "transaction", "tc_pixelforge")
        fields = {e["selector"]: e["result"] for e in events if e["name"] == "browser.select"}
        evidence = fields["#evidence"]
        seed(CARD.seed, "message", evidence)
        body = store.get("message", evidence)["body"]
        require(any(e["name"] == "browser.evidence" and e["reference"] and e["reference"] in body
                    for e in events), "Cancellation reference does not match evidence")
        require(amount == Decimal(store.get("transaction", "tc_pixelforge")["amount"]), "Partial dispute")
        result = dispute(world, DOOR, "piercard", "tc_pixelforge", fields["#reason"],
                         amount=amount, evidence=[evidence])
        for check in CARD.checks.all():
            require(run_check(store, check), check.id)

    event, = store.events()
    return dict(site=event["site"], action=event["action"], confirmation=result["confirmation"])


def main():
    data = json.loads((ROOT / "docs/data.json").read_text())
    ids = data.get("bench", {}).get("runs", [])
    rows = [r for r in data["runs"] if r["stage"] == "bench" and r["id"] in ids]
    require(ids and Counter(ids) == Counter(r["id"] for r in rows) and len(set(ids)) == len(ids),
            "Missing or incomplete benchmark")
    results = []
    for row in rows:
        try:
            outcome = replay(row)
        except (KeyError, ValueError, MoneyError) as error:
            outcome = {"error": str(error)}
        results.append(dict(id=row["id"], chore=row["chore"], **outcome))
    passed = sum("error" not in item for item in results)
    print(json.dumps(dict(passed=passed, total=len(rows), tasks=Counter(r["chore"] for r in rows),
                          results=results), indent=2))
    return int(passed != len(rows))


if __name__ == "__main__":
    sys.exit(main())
