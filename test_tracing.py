"""Local TraceRoot contract checks. Live round-trip coverage lives in test_smol.py."""
import os
import unittest
from unittest.mock import Mock, patch

from tracing import _safe, fetch_trace, trace_run


class TraceTests(unittest.TestCase):
    def test_nested_secrets_are_removed(self):
        with patch.dict(os.environ, NOTTE_API_KEY="not-a-real-key"):
            event = _safe({"payload": [{"api_key": "hello", "error": "bad not-a-real-key"}],
                           "note": "4111 1111 1111 1111", "amount": 6428})
        self.assertEqual(event["payload"], [{"api_key": "[redacted]", "error": "bad [redacted]"}])
        self.assertEqual(event["note"], "[redacted]")
        self.assertEqual(event["amount"], 6428)

    def test_missing_key_emits_no_link(self):
        with patch.dict(os.environ, clear=True), trace_run("dispute", "test") as trace:
            trace.step("browser.read", stage="bill")
            trace.finish(success=True)
            self.assertIsNone(trace.url)
            self.assertIsNone(trace.id)

    @patch("tracing.time.sleep")
    @patch("tracing.requests.get")
    def test_read_retries_during_indexing(self, get, sleep):
        first, second = Mock(status_code=404), Mock(status_code=200)
        second.json.return_value = {"spans": [{"name": "browser.click"}]}
        get.side_effect = [first, second]
        with patch.dict(os.environ, TRACEROOT_API_KEY="fixture"):
            data = fetch_trace("a" * 32)
        self.assertEqual(data, second.json.return_value)
        self.assertEqual(get.call_count, 2)
        self.assertIn("fields=full", get.call_args.args[0])

    @patch("tracing.time.sleep")
    @patch("tracing.requests.get")
    def test_read_rate_limit(self, get, sleep):
        get.side_effect = [Mock(status_code=429, headers={"Retry-After": "12"}), Mock(status_code=200)]
        with patch.dict(os.environ, TRACEROOT_API_KEY="fixture"):
            fetch_trace("b" * 32)
        sleep.assert_any_call(12)
        self.assertEqual(get.call_count, 2)

    @patch("tracing.requests.get")
    def test_invalid_trace_id_never_sent(self, get):
        with self.assertRaises(ValueError):
            fetch_trace("../bad-id")
        get.assert_not_called()


class VerificationTests(unittest.TestCase):
    @patch("verify_traces.fetch_trace")
    def test_verify_events_and_tampering(self, fetch):
        from verify_traces import check_run

        run = dict(id="abc", chore="pay_bill", trace_id="1" * 32, trace="test", success=False,
                   steps=1, seconds=2, error="stop", events=[dict(name="policy", allowed=False)])
        fetch.return_value = dict(
            trace_url="test", session_id="abc", name="chore.pay_bill",
            output='{"success":false,"steps":1,"seconds":2,"error":"stop"}',
            spans=[dict(parent_span_id=None),
                   dict(parent_span_id="root", name="policy", input='{"allowed":false}', output=None)])
        self.assertEqual(check_run(run), 2)
        run["events"][0]["allowed"] = True
        with self.assertRaisesRegex(ValueError, "Audit events differ"):
            check_run(run)

    @patch("verify_traces.fetch_trace")
    def test_verify_excludes_other_projects(self, fetch):
        from verify_traces import verify

        data = {"runs": [{"trace": "https://example.org/projects/other/traces?traceId=123"}]}
        with self.assertRaisesRegex(ValueError, "No receipts"):
            verify(data, "mine")
        fetch.assert_not_called()
