import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from telemetry import evaluate_reading  # noqa: E402


class ReadingTests(unittest.TestCase):
    def test_alert_true_above_threshold(self):
        self.assertTrue(evaluate_reading(35.0, 30.0)["alert"])

    def test_alert_false_below_threshold(self):
        self.assertFalse(evaluate_reading(21.5, 30.0)["alert"])

    def test_threshold_value_preserved(self):
        self.assertEqual(evaluate_reading(10.0, 30.0)["threshold_c"], 30.0)


if __name__ == "__main__":
    unittest.main()
