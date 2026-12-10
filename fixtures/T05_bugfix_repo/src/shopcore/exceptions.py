"""Domain exception hierarchy for ShopCore."""


class ShopCoreError(Exception):
    """Base error for all ShopCore domain failures."""


class NotFoundError(ShopCoreError):
    """Raised when an entity cannot be located."""


class ValidationError(ShopCoreError):
    """Raised on invalid input arguments or malformed domain fields."""


class InsufficientStockError(ShopCoreError):
    """Raised when inventory cannot satisfy an order request."""


class InvalidStateTransitionError(ShopCoreError):
    """Raised when an order status transition is illegal."""


class ConcurrencyConflictError(ShopCoreError):
    """Raised when an optimistic version check fails during concurrent update."""


class CouponError(ShopCoreError):
    """Raised when a coupon cannot be applied."""
