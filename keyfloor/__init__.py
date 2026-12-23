"""Provably optimal access key assignment for menus."""

from .model import candidates, existing_key, strip_marker, tier_of
from .solve import Assignment, assign, audit, mark

__version__ = "1.0.0"
__all__ = ["Assignment", "assign", "audit", "mark", "candidates",
           "existing_key", "strip_marker", "tier_of"]
