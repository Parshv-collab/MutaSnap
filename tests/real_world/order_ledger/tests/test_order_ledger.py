import unittest

from order_ledger import LedgerError, LineItem, OrderLedger


class TestOrderLedger(unittest.TestCase):
    def setUp(self):
        self.ledger = OrderLedger(tax_rate=0.10, free_shipping_threshold=100.0)
        self.ledger.add_stock("BOOK", 10)
        self.ledger.add_stock("PEN", 20)

    def test_confirm_standard_order_with_shipping(self):
        self.ledger.create_order("ORD-1", "standard", [LineItem("BOOK", 2, 15.0)])
        order = self.ledger.confirm_order("ORD-1")
        self.assertEqual(order.status, "confirmed")
        # subtotal=30, shipping=5, tax=3 -> total=38.0
        self.assertEqual(order.total_charged, 38.0)
        self.assertEqual(self.ledger.stock["BOOK"], 8)
        self.assertEqual(self.ledger.revenue, 38.0)

    def test_gold_tier_and_promo_free_shipping(self):
        self.ledger.create_order(
            "ORD-2",
            "gold",
            [LineItem("BOOK", 5, 30.0)],
            promo_code="VIP20",
        )
        order = self.ledger.confirm_order("ORD-2")
        # subtotal=150, rate=0.30 -> discounted=105.0, free shipping=0, tax=10.5 -> 115.5
        self.assertEqual(order.total_charged, 115.5)

    def test_silver_tier_discount(self):
        self.ledger.create_order("ORD-3", "silver", [LineItem("PEN", 10, 8.0)])
        order = self.ledger.confirm_order("ORD-3")
        # subtotal=80, rate=0.05 -> discounted=76.0, item_count=10 -> shipping=5+5*1.5=12.5, tax=7.6 -> 96.1
        self.assertEqual(order.total_charged, 96.1)

    def test_cancel_confirmed_order_restores_stock_and_revenue(self):
        self.ledger.create_order("ORD-4", "standard", [LineItem("BOOK", 3, 20.0)])
        self.ledger.confirm_order("ORD-4")
        cancelled = self.ledger.cancel_order("ORD-4")
        self.assertEqual(cancelled.status, "cancelled")
        self.assertEqual(cancelled.total_charged, 0.0)
        self.assertEqual(self.ledger.stock["BOOK"], 10)
        self.assertEqual(self.ledger.revenue, 0.0)

    def test_validation_errors(self):
        with self.assertRaises(LedgerError):
            OrderLedger(tax_rate=1.0)
        with self.assertRaises(LedgerError):
            self.ledger.add_stock("", 5)
        with self.assertRaises(LedgerError):
            self.ledger.create_order("ORD-5", "platinum", [LineItem("BOOK", 1, 10.0)])
        with self.assertRaises(LedgerError):
            self.ledger.create_order("ORD-5", "standard", [])
        self.ledger.create_order("ORD-5", "standard", [LineItem("BOOK", 99, 10.0)])
        with self.assertRaises(LedgerError):
            self.ledger.confirm_order("ORD-5")

    def test_promo_validation_errors(self):
        self.ledger.create_order("ORD-6", "standard", [LineItem("BOOK", 1, 20.0)], promo_code="VIP20")
        with self.assertRaises(LedgerError):
            self.ledger.confirm_order("ORD-6")

        self.ledger.create_order("ORD-7", "standard", [LineItem("BOOK", 1, 20.0)], promo_code="NOPE")
        with self.assertRaises(LedgerError):
            self.ledger.confirm_order("ORD-7")

    # Note: low_stock_skus() and summary_report() are intentionally not tested yet
    # so MutaSnap can demonstrate uncovered lines alongside covered/killed/survived lines.


if __name__ == "__main__":
    unittest.main()
