"""DATA LAYER (INGESTION STATE ENUM)
    Description: Lifecycle states of the ingestion of a simulated patient.
    Responsibility: Defines the closed set of states stored in the patients table.
    Independence: Plain enum, no dependency on persistence or web frameworks.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Standard library
from enum import Enum

#endregion

#region Ingestion State

class IngestionState(str, Enum):
    """
        State of the ingestion of a patient.

        A patient is created IDLE; the other states are reached when the
        ingestion is started, paused, stopped, completed or fails.
    """

    IDLE = "IDLE"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

#endregion