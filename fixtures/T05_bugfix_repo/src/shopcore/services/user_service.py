"""User management service."""

from shopcore.exceptions import NotFoundError, ValidationError
from shopcore.models import User
from shopcore.storage import AuditStore, MemoryDB
from shopcore.utils import generate_id, validate_email


class UserService:
    def __init__(self, db: MemoryDB, audit: AuditStore | None = None) -> None:
        self.db = db
        self.audit = audit

    def register_user(self, email: str, display_name: str, tier: str = "standard") -> User:
        normalized_email = validate_email(email)
        name = display_name.strip()
        if not name:
            raise ValidationError("display_name cannot be empty")
        if tier not in ("standard", "vip", "enterprise"):
            raise ValidationError(f"Unsupported user tier: {tier}")
        user = User(
            user_id=generate_id("usr"),
            email=normalized_email,
            display_name=name,
            tier=tier,
        )
        self.db.save_user(user)
        if self.audit:
            self.audit.append("USER_REGISTERED", "user", user.user_id, {"tier": tier})
        return user

    def get_user(self, user_id: str) -> User:
        user = self.db.get_user(user_id)
        if user is None:
            raise NotFoundError(f"User not found: {user_id}")
        return user

    def upgrade_tier(self, user_id: str, new_tier: str) -> User:
        if new_tier not in ("standard", "vip", "enterprise"):
            raise ValidationError(f"Unsupported user tier: {new_tier}")
        user = self.get_user(user_id)
        user.tier = new_tier
        self.db.save_user(user)
        if self.audit:
            self.audit.append("USER_TIER_UPDATED", "user", user.user_id, {"tier": new_tier})
        return user
