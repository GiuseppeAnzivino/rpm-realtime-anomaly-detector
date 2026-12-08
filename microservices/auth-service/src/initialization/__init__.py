"""INITIALIZATION PACKAGE
    Description: Entry point for startup initialization routines of the Auth-Service microservice.
    Responsibility: Re-exports database schema initialization and administrator bootstrap helpers from a single location.
    Independence: Exposes the initialization functions without adding extra side effects at import time.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

from initialization.admin_bootstrap import bootstrap_admin
from initialization.init_db import init_db

#endregion

__all__ = [
    "bootstrap_admin",
    "init_db",
]