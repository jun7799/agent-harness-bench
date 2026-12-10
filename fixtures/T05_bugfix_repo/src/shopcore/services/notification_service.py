"""In-memory notification dispatcher for order events."""

from dataclasses import dataclass

from shopcore.models import Order, User
from shopcore.utils import format_order_summary


@dataclass(frozen=True)
class Notification:
    recipient: str
    channel: str
    subject: str
    body: str


class NotificationService:
    def __init__(self) -> None:
        self.sent: list[Notification] = []

    def notify_order_update(self, user: User, order: Order, channel: str = "email") -> Notification:
        note = Notification(
            recipient=user.email,
            channel=channel,
            subject=f"Order {order.order_id} is now {order.status.value}",
            body=format_order_summary(order),
        )
        self.sent.append(note)
        return note
