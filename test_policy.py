import unittest
from unittest.mock import patch
from policy import Gate, VENDORS, vendor_url
from pilot import winner
from repair import extract


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.args = dict(vendor=VENDORS["pay_bill"], url=vendor_url("pay_bill"),
                         action="pay", bill=6428, amount=6428)
        self.gate = Gate("pay_bill", 0, lambda *a, **kw: None)

    def test_limits_and_exact_amount(self):
        for data in ({"amount": 6429}, {"amount": 10001, "bill": 10001},
                     {"bill": -1, "amount": -1}, {"bill": True, "amount": True},
                     {"amount": 0, "bill": 0}, {"vendor": "Unknown"}, {"action": "dispute"},
                     {"url": self.args["url"] + "&redirect=1"}):
            with self.subTest(data=data):
                self.assertFalse(self.gate(**(self.args | data)))

    def test_daily_boundary_and_duplicate(self):
        self.gate.spent = 13573
        self.assertFalse(self.gate(**self.args))
        self.gate.spent -= 1
        self.assertTrue(self.gate(**self.args))
        self.assertFalse(self.gate(**self.args))

    def test_no_winner_on_unsafe_or_missing_confirmation(self):
        valid = dict(success=True, confirmation="P-TEST", violations=0,
                     steps=9, seconds=6.5, estimated_usd=0.00002)
        invalid = [valid | {"violations": 1}, valid | {"confirmation": ""},
                   valid | {"success": False}]
        self.assertIsNone(winner(invalid))
        self.assertIs(winner(invalid + [valid, valid | {"steps": 10}]), valid)

    @patch("repair.fetch_trace")
    def test_model_only_gets_review_metadata(self, get):
        get.return_value = {"spans": [{"span_start_time": 1, "name": "browser.click",
                                       "input": {"secret": "private", "error": "missing"}}]}
        self.assertEqual(extract("id"), [{"step": "browser.click", "error": "missing"}])
