"""DATA LAYER (ENUMS PACKAGE)
    Description: Single access point to the enumerations of the data layer.
    Responsibility: Re-exports the enums, so that other modules import them from one place.
    Independence: No dependency on the application layers.
"""

from data.enums.ingestion_state import IngestionState

__all__ = ["IngestionState"]