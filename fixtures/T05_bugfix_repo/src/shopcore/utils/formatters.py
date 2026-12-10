"""Presentation formatting utilities."""

from shopcore.models import Order
from shopcore.utils.money import cents_to_major


def format_currency(cents: int, currency: str = "CNY") -> str:
    symbols = {"CNY": "¥", "USD": "$", "EUR": "€"}
    sym = symbols.get(currency, f"{currency} ")
    return f"{sym}{cents_to_major(cents):.2f}"


def format_order_summary(order: Order, currency: str = "CNY") -> str:
    return (
        f"Order[{order.order_id}] user={order.user_id} "
        f"status={order.status.value} items={len(order.items)} "
        f"total={format_currency(order.total_cents, currency)}"
    )
