"""Authentication state carried from the UI into the agent."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CustomerAuth:
    """Signed-in Meridian customer (after PIN verification)."""

    verified: bool = False
    customer_id: str | None = None  # UUID from MCP / tool output
    email: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "verified": self.verified,
            "customer_id": self.customer_id,
            "email": self.email,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> CustomerAuth:
        if not data:
            return cls()
        return cls(
            verified=bool(data.get("verified")),
            customer_id=data.get("customer_id"),
            email=data.get("email"),
        )
