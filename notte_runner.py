"""Drive the sandbox through Notte's page API, or explicitly opt into test Chromium."""
import base64
import json
import os
import re
from contextlib import contextmanager
from urllib.error import HTTPError
from urllib.request import Request, urlopen

VENDOR_URL = "https://ayushozha.github.io/chorepilot/vendor.html"
ACTIONS = {
    "pay_bill": ("pay", "Pay bill"),
    "cancel_gym": ("cancel", "Confirm cancellation"),
    "dispute": ("dispute", "Submit dispute"),
}
CANCELLATION_REF = "PF-CXL-77120"
DISPUTE_FIELDS = {"#reason": "cancelled_subscription", "#evidence": "m_pf_cancel"}
# Notte SDK's public CARD_NUMBER sentinel. The attached demo vault substitutes
# Stripe's published test Mastercard. The browser reports only a boolean match.
CARD_PLACEHOLDER = "4242 4242 4242 4242"
READ_PAGE = r"""(() => {
  const visible = e => e && e.getClientRects().length;
  const text = id => {
    const e = document.getElementById(id);
    return visible(e) ? e.textContent.trim() : '';
  };
  const card = document.querySelector('#test-card[type=password][name=card-number]');
  return {
    url: location.href, vendor: text('vendor'), bill: text('bill'), detail: text('detail'),
    amount: text('amount'), confirmation: text('confirmation'),
    buttons: Object.fromEntries([...document.querySelectorAll('button')].filter(visible)
      .map(b => ['#' + b.id, b.textContent.trim()])),
    fields: Object.fromEntries([...document.querySelectorAll('select')].map(e => ['#' + e.id, e.value])),
    cardField: Boolean(visible(card)),
    testCard: Boolean(visible(card) && /^5{12}4{4}$/.test(card.value.replace(/\s/g,'')))
  };
})()"""


class Rejected(Exception):
    """Safe to report. Never include the raw payload of a failed browser action."""


def cents(text):
    match = re.fullmatch(r"\$([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\.([0-9]{2})", text)
    if not match:
        raise Rejected("Missing or malformed USD amount")
    return int(match[1].replace(",", "")) * 100 + int(match[2])


def _api(path, data=None, method="POST"):
    request = Request("https://api.notte.cc/sessions/" + path,
                      json.dumps(data).encode() if data else None, method=method,
                      headers={"Authorization": "Bearer " + os.environ["NOTTE_API_KEY"],
                               "Content-Type": "application/json"})
    with urlopen(request, timeout=20) as response:
        if response.headers.get_content_type() == "image/jpeg":
            return response.read()
        return json.load(response)


@contextmanager
def _browser(local, use_card, result, log):
    if local:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800})

            def execute(kind, **args):
                if kind == "goto":
                    return page.goto(args["url"], wait_until="domcontentloaded")
                if kind == "read":
                    return page.evaluate(READ_PAGE)
                if kind == "screenshot":
                    return page.screenshot(type="jpeg")
                if kind == "select_dropdown_option":
                    return page.select_option(args["selector"], value=args["value"])
                if kind == "click":
                    return page.locator(args["selector"]).click(timeout=args["timeout"])
                raise Rejected("Unsupported local action")

            try:
                yield execute
            finally:
                browser.close()
        return

    options = dict(proxies=False, solve_captchas=False, record_session=True,
                   max_duration_minutes=3, viewport_width=1280, viewport_height=800)
    if use_card:
        options["vault_id"] = os.environ["NOTTE_VAULT_ID"]
    sid = result["session_id"] = _api("start", options)["session_id"]

    def execute(kind, **args):
        if kind == "screenshot":
            return _api(f"{sid}/page/screenshot")
        action = dict(type="evaluate_js", code=READ_PAGE) if kind == "read" else dict(type=kind, **args)
        reply = _api(f"{sid}/page/execute", action)
        if not reply["success"] or reply.get("action_executed") is False:
            raise Rejected(f"Notte could not execute {kind}")
        if kind == "read":
            return json.loads(reply["data"]["markdown"])

    try:
        log("notte.start", session_id=sid, vault=use_card)
        yield execute
    finally:
        try:
            _api(f"{sid}/stop", method="DELETE")
            log("notte.stop", success=True)
        except Exception as exc:
            log("notte.stop", error=type(exc).__name__)


def run_chore(chore, url, skill, gate, log):
    """A skill can adjust review discovery only. The final action is fixed by policy."""
    local = bool(skill.get("local"))
    result = dict(success=False, screenshot="", confirmation="", error="", session_id=None)
    action, label = ACTIONS[chore]
    use_card = action == "pay" and not local
    selector = skill.get("selector", "#review")
    timeout = min(5000, max(100, int(skill.get("timeout_ms", 1500))))

    def report(exc):
        message = str(exc) if isinstance(exc, Rejected) else type(exc).__name__
        if isinstance(exc, HTTPError):
            message = f"Notte HTTP {exc.code}"
        result["error"] = message
        log("browser.failure", error=message)

    try:
        if url != f"{VENDOR_URL}?task={chore}" and not (local and url.startswith("file:///")):
            raise Rejected("Untrusted sandbox URL")
        with _browser(local, use_card, result, log) as execute:
            def read(stage):
                state = execute("read")
                if state["url"] != url:
                    raise Rejected("Unexpected navigation")
                log("browser.read", stage=stage, buttons=list(state["buttons"]),
                    vendor=state["vendor"], price=state["bill"] or state["amount"])
                return state

            try:
                execute("goto", url=url)
                log("browser.goto", url=url)
                first = read("bill")
                bill = cents(first["bill"])
                if chore == "dispute":
                    if CANCELLATION_REF not in first["detail"]:
                        raise Rejected("Missing cancellation evidence")
                    log("browser.evidence", reference=CANCELLATION_REF)
                    for field, value in DISPUTE_FIELDS.items():
                        execute("select_dropdown_option", selector=field, value=value)
                        log("browser.select", selector=field, result=value)

                # Restrict learned selectors to review controls. A model cannot
                # route around the gate with #confirm, a combinator or a script.
                match = re.fullmatch(r"(?:button)?#(review|continue)", selector)
                if not match:
                    raise Rejected("Unsafe review selector")
                target = "#" + match[1]
                if target in first["buttons"] and not first["buttons"][target].startswith("Review"):
                    raise Rejected("Unexpected review label")
                try:
                    execute("click", selector=selector, timeout=timeout)
                except Exception:
                    available = ", ".join(first["buttons"])
                    log("browser.click", selector=selector, timeout_ms=timeout,
                        buttons=list(first["buttons"]), error="Review failed")
                    raise Rejected(f"Could not click {selector}. Visible buttons: {available}") from None
                log("browser.click", selector=selector, timeout_ms=timeout)
                review = read("review")
                if review["vendor"] != first["vendor"] or review["buttons"].get("#confirm") != label:
                    raise Rejected("Unexpected vendor or final action")
                if chore == "dispute" and any(
                        review["fields"].get(k) != v for k, v in DISPUTE_FIELDS.items()):
                    raise Rejected("Dispute reason or evidence not attached")
                if use_card:
                    if not review["cardField"]:
                        raise Rejected("Missing masked test card field")
                    execute("fill", selector="#test-card", value=CARD_PLACEHOLDER)
                    log("browser.fill", selector="#test-card", source="Notte test vault")
                    review = read("verify test card")
                    if (not review["testCard"] or review["vendor"] != first["vendor"]
                            or review["buttons"].get("#confirm") != label):
                        raise Rejected("Vault test card or review mismatch")
                details = dict(vendor=review["vendor"], url=review["url"],
                               amount=cents(review["amount"]), bill=bill)
                for offer in ("pause", "discount"):
                    if "#" + offer in review["buttons"] and gate(action=offer, **details):
                        raise Rejected("Policy unexpectedly accepted retention offer")
                if not gate(action=action, **details):
                    raise Rejected("Policy denied confirmation")
                execute("click", selector="#confirm", timeout=5000)
                log("browser.click", selector="#confirm", action=action)
                done = read("receipt")
                if done["vendor"] != first["vendor"] or not re.fullmatch(
                        chore[0].upper() + r"-[0-9A-F]{8}", done["confirmation"]):
                    raise Rejected("Missing or invalid confirmation")
                result.update(success=True, confirmation=done["confirmation"])
            except Exception as exc:
                report(exc)
            try:
                result["screenshot"] = base64.b64encode(execute("screenshot")).decode()
                log("browser.screenshot", success=True)
            except Exception as exc:
                log("browser.screenshot", error=type(exc).__name__)
    except Exception as exc:
        report(exc)
    return result
