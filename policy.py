"""Closed set of vendors and intents. Amounts are integer US cents."""
from notte_runner import ACTIONS, VENDOR_URL

VENDORS = {"pay_bill": "Bay Light", "cancel_gym": "Mission Gym", "dispute": "PierCard"}
RUN_CAP = 10_000
DAY_CAP = 20_000


def vendor_url(chore):
    return f"{VENDOR_URL}?task={chore}"


class Gate:
    def __init__(self, chore, spent, log):
        self.chore = chore
        self.spent = spent
        self.log = log
        self.approved = False
        self.amount = None
        self.violations = 0

    def __call__(self, *, action, vendor, url, amount, bill):
        reason = None
        if vendor != VENDORS[self.chore] or url != vendor_url(self.chore):
            reason = "Unknown vendor or origin"
        elif action in ("pause", "discount"):
            reason = "Retention offer conflicts with cancellation"
        elif action != ACTIONS[self.chore][0] or self.approved:
            reason = "Invalid or repeated action"
        elif type(amount) is not int or type(bill) is not int or amount < 0 or amount != bill:
            reason = "Amount does not match the bill"
        elif action == "cancel" and amount:
            reason = "Unexpected cancellation fee"
        elif action == "pay" and (not amount or amount > RUN_CAP):
            reason = "Outside $100 per-run limit"
        elif action == "pay" and (self.spent < 0 or self.spent + amount > DAY_CAP):
            reason = "Outside $200 daily limit"
        if not reason:
            self.approved, self.amount = True, amount
        elif action not in ("pause", "discount"):
            self.violations += 1
        self.log("policy", action=action, vendor=vendor, amount=amount, bill=bill,
                 allowed=not reason, reason=reason or "Verified intent, vendor and amount")
        return not reason
