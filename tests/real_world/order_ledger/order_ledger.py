"""Single-file order and inventory ledger engine for real-world MutaSnap validation."""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


class LedgerError(ValueError):
    """Raised when an order or inventory operation violates business rules."""


@dataclass
class LineItem:
    sku: str
    quantity: int
    unit_price: float

    def subtotal(self) -> float:
        if self.quantity <= 0:
            raise LedgerError("Quantity must be positive.")
        if self.unit_price < 0:
            raise LedgerError("Unit price cannot be negative.")
        return round(self.quantity * self.unit_price, 2)


@dataclass
class Order:
    order_id: str
    customer_tier: str
    items: List[LineItem] = field(default_factory=list)
    promo_code: Optional[str] = None
    status: str = "draft"
    total_charged: float = 0.0


PROMO_DISCOUNTS: Dict[str, float] = {
    "WELCOME10": 0.10,
    "VIP20": 0.20,
}


class OrderLedger:
    """Tracks inventory, order lifecycle, discounts, shipping, and refunds."""

    def __init__(self, tax_rate: float = 0.08, free_shipping_threshold: float = 100.0) -> None:
        if tax_rate < 0 or tax_rate >= 1:
            raise LedgerError("Tax rate must be in [0, 1).")
        self.tax_rate = tax_rate
        self.free_shipping_threshold = free_shipping_threshold
        self.stock: Dict[str, int] = {}
        self.orders: Dict[str, Order] = {}
        self.revenue: float = 0.0

    def add_stock(self, sku: str, quantity: int) -> int:
        if not sku or quantity <= 0:
            raise LedgerError("SKU must be non-empty and quantity positive.")
        self.stock[sku] = self.stock.get(sku, 0) + quantity
        return self.stock[sku]

    def create_order(
        self,
        order_id: str,
        customer_tier: str,
        items: List[LineItem],
        promo_code: Optional[str] = None,
    ) -> Order:
        if order_id in self.orders:
            raise LedgerError(f"Duplicate order_id: {order_id}")
        if customer_tier not in ("standard", "silver", "gold"):
            raise LedgerError(f"Unknown customer tier: {customer_tier}")
        if not items:
            raise LedgerError("Order must contain at least one item.")
        order = Order(
            order_id=order_id,
            customer_tier=customer_tier,
            items=list(items),
            promo_code=promo_code,
        )
        self.orders[order_id] = order
        return order

    def calculate_discount_rate(self, order: Order, subtotal: float) -> float:
        rate = 0.0
        if order.customer_tier == "gold" and subtotal >= 50.0:
            rate += 0.10
        elif order.customer_tier == "silver" and subtotal >= 75.0:
            rate += 0.05

        if order.promo_code is not None:
            if order.promo_code not in PROMO_DISCOUNTS:
                raise LedgerError(f"Invalid promo code: {order.promo_code}")
            if order.promo_code == "VIP20" and order.customer_tier != "gold":
                raise LedgerError("VIP20 requires gold tier.")
            rate += PROMO_DISCOUNTS[order.promo_code]

        if rate > 0.30:
            rate = 0.30
        return round(rate, 4)

    def calculate_shipping(self, discounted_subtotal: float, item_count: int) -> float:
        if discounted_subtotal >= self.free_shipping_threshold:
            return 0.0
        base = 5.0
        if item_count > 5:
            base += (item_count - 5) * 1.5
        return round(base, 2)

    def confirm_order(self, order_id: str) -> Order:
        order = self._get_order(order_id)
        if order.status != "draft":
            raise LedgerError(f"Cannot confirm order in status: {order.status}")

        for item in order.items:
            available = self.stock.get(item.sku, 0)
            if available < item.quantity:
                raise LedgerError(f"Insufficient stock for {item.sku}")

        subtotal = round(sum(item.subtotal() for item in order.items), 2)
        discount_rate = self.calculate_discount_rate(order, subtotal)
        discounted = round(subtotal * (1.0 - discount_rate), 2)
        total_units = sum(item.quantity for item in order.items)
        shipping = self.calculate_shipping(discounted, total_units)
        tax = round(discounted * self.tax_rate, 2)
        total = round(discounted + shipping + tax, 2)

        for item in order.items:
            self.stock[item.sku] -= item.quantity

        order.status = "confirmed"
        order.total_charged = total
        self.revenue = round(self.revenue + total, 2)
        return order

    def cancel_order(self, order_id: str) -> Order:
        order = self._get_order(order_id)
        if order.status == "cancelled":
            raise LedgerError("Order is already cancelled.")
        if order.status == "confirmed":
            for item in order.items:
                self.stock[item.sku] = self.stock.get(item.sku, 0) + item.quantity
            self.revenue = round(self.revenue - order.total_charged, 2)
            order.total_charged = 0.0
        order.status = "cancelled"
        return order

    def low_stock_skus(self, threshold: int = 5) -> List[str]:
        return sorted(sku for sku, qty in self.stock.items() if qty <= threshold)

    def summary_report(self) -> Dict[str, object]:
        confirmed = [o for o in self.orders.values() if o.status == "confirmed"]
        cancelled = [o for o in self.orders.values() if o.status == "cancelled"]
        return {
            "total_orders": len(self.orders),
            "confirmed_count": len(confirmed),
            "cancelled_count": len(cancelled),
            "revenue": self.revenue,
        }

    def _get_order(self, order_id: str) -> Order:
        if order_id not in self.orders:
            raise LedgerError(f"Order not found: {order_id}")
        return self.orders[order_id]
