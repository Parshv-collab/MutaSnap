import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import pricing


class TestPricingStrong(unittest.TestCase):
    def test_regular_order(self):
        self.assertEqual(pricing.total_price(100, 5), 500)

    def test_bulk_boundary(self):
        self.assertEqual(pricing.total_price(100, 10), 900.0)

    def test_discount_applied(self):
        self.assertEqual(pricing.total_price(100, 10, 50), 850.0)

    def test_zero_discount(self):
        self.assertEqual(pricing.total_price(100, 5, 0), 500)

    def test_small_discount(self):
        self.assertEqual(pricing.total_price(100, 5, 1), 499)


if __name__ == "__main__":
    unittest.main()
