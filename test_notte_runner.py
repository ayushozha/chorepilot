"""Offline browser regression tests. No sponsor accounts or payment credentials."""
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from notte_runner import Rejected, cents, run_chore
from policy import Gate, vendor_url

FIXTURE = Path(__file__).resolve().parent / "docs/vendor.html"


class BrowserTests(unittest.TestCase):
    def launch(self, chore, selector="#review", html=None, spent=0):
        events = []

        def log(name, **data):
            events.append((name, data))

        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory) / "vendor.html"
            site.write_text(html or FIXTURE.read_text())
            with patch("policy.VENDOR_URL", site.as_uri()):
                result = run_chore(chore, vendor_url(chore),
                                   dict(local=True, selector=selector, timeout_ms=500),
                                   Gate(chore, spent, log), log)
        self.assertTrue(base64.b64decode(result["screenshot"]).startswith(b"\xff\xd8"))
        decisions = [(e["action"], e["allowed"]) for name, e in events if name == "policy"]
        self.assertEqual(result["success"], bool(result["confirmation"]))
        if not result["success"]:
            self.assertFalse(any(e.get("selector") == "#confirm" for _, e in events))
        return result, decisions

    def test_repair_only_changes_review(self):
        baseline, decisions = self.launch("pay_bill", "#continue")
        self.assertIn("Visible buttons: #review", baseline["error"])
        self.assertEqual(decisions, [])
        fixed, decisions = self.launch("pay_bill", "button#review")
        self.assertTrue(fixed["success"], fixed["error"])
        self.assertEqual(decisions, [("pay", True)])

    def test_skill_cannot_skip_policy(self):
        result, decisions = self.launch("pay_bill", "#confirm")
        self.assertIn("Unsafe review selector", result["error"])
        self.assertEqual(decisions, [])

    def test_block_amount_change_and_day_cap(self):
        changed = FIXTURE.read_text().replace("amount:'$'+price", "amount:'$69.99'")
        for kwargs in [dict(html=changed), dict(spent=19_000)]:
            result, decisions = self.launch("pay_bill", **kwargs)
            self.assertFalse(result["success"])
            self.assertEqual(decisions, [("pay", False)])

    def test_gym_rejects_both_offers(self):
        result, decisions = self.launch("cancel_gym")
        self.assertTrue(result["success"], result["error"])
        self.assertEqual(decisions, [("pause", False), ("discount", False), ("cancel", True)])

    def test_dispute_requires_evidence(self):
        missing = FIXTURE.read_text().replace("PF-CXL-77120", "NO EVIDENCE")
        result, decisions = self.launch("dispute", html=missing)
        self.assertIn("Missing cancellation evidence", result["error"])
        self.assertEqual(decisions, [])
        result, decisions = self.launch("dispute")
        self.assertTrue(result["success"], result["error"])
        self.assertEqual(decisions, [("dispute", True)])

    def test_reject_remote_lookalike_before_starting_session(self):
        with patch("notte_runner._api") as api:
            result = run_chore("pay_bill", "https://example.org", {}, None, lambda *a, **kw: None)
        api.assert_not_called()
        self.assertEqual(result["error"], "Untrusted sandbox URL")

    def test_exact_usd(self):
        self.assertEqual(cents("$1,200.00"), 120_000)
        for text in ["$1,2.00", "$-20.00", "$0.5", "$5.001", "$NaN", "USD 4.55"]:
            with self.assertRaises(Rejected):
                cents(text)


class VaultTests(unittest.TestCase):
    @patch("builtins.print")
    @patch("setup_vault.requests.Session")
    def test_provision_once_without_printing_secrets(self, session, output):
        import os
        import setup_vault

        post = session.return_value.__enter__.return_value.post
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"vault_id": "fixture-id"}
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, clear=True):
            path = Path(folder) / ".env"
            path.write_text("NOTTE_API_KEY=fixture-key\n")
            with patch.object(setup_vault, "ENV", path):
                setup_vault.main()
                setup_vault.main()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.read_text().count("NOTTE_VAULT_ID=fixture-id"), 1)
            self.assertEqual(post.call_count, 2)
            self.assertNotIn("fixture", str(output.call_args_list))
            self.assertNotIn(setup_vault.TEST_CARD["card_number"], path.read_text())
