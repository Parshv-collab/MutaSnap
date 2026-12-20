import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import pricing


class TestPricingWeak(unittest.TestCase):
    def test_basic_order(self):
        self.assertGreater(pricing.total_price(100, 5), 0)

    def test_bulk_order(self):
        self.assertGreater(pricing.total_price(100, 12, 10), 0)


if __name__ == "__main__":
    unittest.main()
