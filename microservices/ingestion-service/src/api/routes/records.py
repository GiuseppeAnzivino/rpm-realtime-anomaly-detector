"""API LAYER (RECORD ROUTES)
    Description: Dataset record endpoints of the Ingestion-Service microservice.
    Responsibility: Exposes GET /records, the list of the records that can be chosen when creating a patient.
    Independence: Reads only from the dataset catalog.
"""

from __future__ import annotations # Defer type annotation evaluation

#region Import

# Third party
from fastapi import APIRouter, Depends

# Api layer
from api.dependencies import get_catalog
from api.schemas import DatasetRecordResponse

# Business layer
from business.services import DatasetCatalog

#endregion

router = APIRouter(prefix="/records", tags=["records"])

#region Routes

@router.get("", response_model=list[DatasetRecordResponse])
def list_records(catalog: DatasetCatalog = Depends(get_catalog)) -> list[DatasetRecordResponse]:
    """List the records supported by the catalog.

    Args:
        catalog: Dataset catalog.

    Returns:
        The readable records with the data shown in the dropdown.
    """
    return [DatasetRecordResponse.from_record(record) for record in catalog.list_records()]

#endregion