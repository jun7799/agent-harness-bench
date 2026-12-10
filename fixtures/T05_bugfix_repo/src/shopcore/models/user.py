from dataclasses import dataclass, field


@dataclass
class User:
    user_id: str
    email: str
    display_name: str
    tier: str = "standard"  # standard | vip | enterprise
    active: bool = True
    tags: list[str] = field(default_factory=list)

    def is_vip(self) -> bool:
        return self.tier in ("vip", "enterprise")
