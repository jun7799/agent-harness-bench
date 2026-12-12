"""Execution request context."""

from dataclasses import dataclass


@dataclass
class RequestContext:
    user_id: str
