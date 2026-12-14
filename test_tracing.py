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

    @patch("tracing.requests.get")
    def test_invalid_trace_id_never_sent(self, get):
        with self.assertRaises(ValueError):
            fetch_trace("../bad-id")
        get.assert_not_called()
