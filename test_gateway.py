"""Offline tests for routing and fallback behavior."""

import unittest
from unittest.mock import patch, MagicMock
import gateway_app as app


def fake_response():
    response = MagicMock()
    response.choices[0].message.content = "positive"
    response.usage.prompt_tokens = 10
    response.usage.completion_tokens = 1
    response.usage.total_tokens = 11
    return response


class GatewayTests(unittest.TestCase):

    def setUp(self):
        app.CALL_HISTORY.clear()

        cost_patch = patch(
            "gateway_app.litellm.completion_cost",
            return_value=0.00001,
        )

        cost_patch.start()
        self.addCleanup(cost_patch.stop)

    @patch("gateway_app.litellm.completion")
    def test_easy_routing(self, completion):
        completion.return_value = fake_response()

        app.classify_sentiment("Excellent product")

        self.assertEqual(
            completion.call_args.kwargs["model"],
            app.EASY_MODEL,
        )

    @patch("gateway_app.litellm.completion")
    def test_hard_routing(self, completion):
        completion.return_value = fake_response()

        app.explain_bug("x = 1 / 0")

        self.assertEqual(
            completion.call_args.kwargs["model"],
            app.HARD_MODEL,
        )

    @patch("gateway_app.litellm.completion")
    def test_primary_error_fallback(self, completion):
        completion.side_effect = [
            RuntimeError("Primary failure"),
            fake_response(),
        ]

        result = app.call_model(app.HARD_MODEL, "Test")

        self.assertEqual(result, "positive")
        self.assertEqual(completion.call_count, 2)
        self.assertEqual(
            completion.call_args.kwargs["model"],
            app.FALLBACK_MODEL,
        )
        self.assertTrue(
            app.CALL_HISTORY[-1]["fallback_used"]
        )

    @patch("gateway_app.litellm.completion")
    def test_timeout_fallback(self, completion):
        completion.side_effect = [
            TimeoutError("Request timed out"),
            fake_response(),
        ]

        app.call_model(app.EASY_MODEL, "Test")

        self.assertEqual(completion.call_count, 2)
        self.assertTrue(
            app.CALL_HISTORY[-1]["fallback_used"]
        )

    @patch("gateway_app.litellm.completion")
    def test_double_failure_no_loop(self, completion):
        completion.side_effect = RuntimeError("Unavailable")

        with self.assertRaises(RuntimeError):
            app.call_model(app.HARD_MODEL, "Test")

        self.assertEqual(completion.call_count, 2)

    @patch("gateway_app.litellm.completion")
    def test_fallback_is_not_repeated(self, completion):
        completion.side_effect = RuntimeError("Unavailable")

        with self.assertRaises(RuntimeError):
            app.call_model(app.FALLBACK_MODEL, "Test")

        self.assertEqual(completion.call_count, 1)

    @patch("gateway_app.litellm.completion")
    def test_invalid_task(self, completion):
        with self.assertRaises(ValueError):
            app.route("unknown", "Test")

        completion.assert_not_called()

    @patch("gateway_app.litellm.completion")
    def test_cost_and_latency_recorded(self, completion):
        completion.return_value = fake_response()

        app.classify_sentiment("Great")

        record = app.CALL_HISTORY[-1]

        self.assertGreaterEqual(record["latency_s"], 0)
        self.assertEqual(record["cost_usd"], 0.00001)
        self.assertEqual(record["total_tokens"], 11)

    @patch("gateway_app.litellm.completion")
    def test_pricing_error_does_not_repeat_request(
        self, completion
    ):
        completion.return_value = fake_response()

        with patch(
            "gateway_app.litellm.completion_cost",
            side_effect=ValueError("Unknown price"),
        ):
            result = app.call_model(app.EASY_MODEL, "Test")

        self.assertEqual(result, "positive")
        self.assertEqual(completion.call_count, 1)
        self.assertIsNone(
            app.CALL_HISTORY[-1]["cost_usd"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
