import unittest
from Bot.app.utils.helpers import (
    parse_currency_to_float,
    calculate_expected_amount,
    match_ipo_name,
    extract_ipo_identity,
)


class TestHelpers(unittest.TestCase):
    def test_parse_currency_to_float(self):
        self.assertEqual(parse_currency_to_float("100"), 100.0)
        self.assertEqual(parse_currency_to_float("NPR 1,000.00"), 1000.0)
        self.assertEqual(parse_currency_to_float("20260.0"), 20260.0)
        self.assertIsNone(parse_currency_to_float(""))
        self.assertIsNone(parse_currency_to_float(None))

    def test_calculate_expected_amount(self):
        self.assertEqual(calculate_expected_amount(10, 100.0), 1000.0)
        self.assertEqual(calculate_expected_amount(50, 100.0), 5000.0)
        self.assertEqual(calculate_expected_amount(10, 150.0), 1500.0)

    def test_match_ipo_name(self):
        full = "Beni Hydropower Project Limited - For General Public (BENI) IPO Ordinary Shares"
        self.assertTrue(match_ipo_name("Beni Hydropower", full))
        self.assertTrue(match_ipo_name("beni", full))
        self.assertTrue(match_ipo_name("BENI", full))
        self.assertFalse(match_ipo_name("Nabil Bank", full))

    def test_extract_ipo_identity(self):
        self.assertEqual(
            extract_ipo_identity("Himalayan Hydro Limited\nOrdinary Shares\nApply", "Apply"),
            "Himalayan Hydro Limited",
        )
        self.assertEqual(
            extract_ipo_identity("Solukhumbu Hydropower Limited - For General Public Apply", "Apply"),
            "Solukhumbu Hydropower Limited",
        )
        self.assertEqual(
            extract_ipo_identity(
                "Him Parbat Hydropower Limited - For General Public (HPHL)\nIPO\nOrdinary Shares\nApply",
                "Apply",
            ),
            "Him Parbat Hydropower Limited",
        )
        self.assertEqual(extract_ipo_identity("Apply", "Apply"), "")


if __name__ == "__main__":
    unittest.main()
