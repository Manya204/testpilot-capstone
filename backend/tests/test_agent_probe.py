"""Unit tests for agent_probe.calculate_pass_percentage (unittest, approved one-time exception)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_probe import calculate_pass_percentage  # noqa: E402


class CalculatePassPercentageTests(unittest.TestCase):
    def test_normal_input_returns_expected_percentage(self):
        self.assertEqual(calculate_pass_percentage(8, 10), 80.0)

    def test_result_is_rounded_to_two_decimals_down(self):
        self.assertEqual(calculate_pass_percentage(1, 3), 33.33)

    def test_result_is_rounded_to_two_decimals_up(self):
        self.assertEqual(calculate_pass_percentage(2, 3), 66.67)

    def test_single_test_passed_of_one_returns_100(self):
        self.assertEqual(calculate_pass_percentage(1, 1), 100.0)

    def test_zero_total_returns_zero(self):
        self.assertEqual(calculate_pass_percentage(0, 0), 0.0)

    def test_all_tests_passed_returns_100(self):
        self.assertEqual(calculate_pass_percentage(25, 25), 100.0)

    def test_no_tests_passed_returns_zero(self):
        self.assertEqual(calculate_pass_percentage(0, 5), 0.0)

    def test_negative_passed_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_pass_percentage(-1, 5)

    def test_negative_total_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_pass_percentage(1, -5)

    def test_both_negative_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_pass_percentage(-1, -1)

    def test_passed_greater_than_total_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_pass_percentage(6, 5)

    def test_passed_positive_with_zero_total_raises_value_error(self):
        with self.assertRaises(ValueError):
            calculate_pass_percentage(1, 0)

    def test_invalid_types_raise_type_error(self):
        invalid_cases = [
            ("string passed", ("1", 5)),
            ("float passed", (1.5, 5)),
            ("none passed", (None, 5)),
            ("bool passed", (True, 5)),
            ("string total", (1, "5")),
            ("float total", (1, 5.0)),
            ("none total", (1, None)),
            ("bool total", (1, True)),
            ("list passed", ([1], 5)),
        ]
        for label, args in invalid_cases:
            with self.subTest(label):
                with self.assertRaises(TypeError):
                    calculate_pass_percentage(*args)


if __name__ == "__main__":
    unittest.main()
