"""
API Routes Package
"""

# Phase 1 Routers
from . import health, services, cicd_logs, webhooks, system
# Phase 2 Routers
from . import solutions, analysis, app_logs, feedback, git, learning

__all__ = [
    # Phase 1
    "health",
    "services",
    "cicd_logs",
    "webhooks",
    "system",
    # Phase 2
    "solutions",
    "analysis",
    "app_logs",
    "feedback",
    "git",
    "learning"
]
