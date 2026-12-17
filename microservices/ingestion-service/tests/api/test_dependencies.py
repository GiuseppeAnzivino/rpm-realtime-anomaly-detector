"""TEST SUITE (UNIT TESTS)
    Description: Tests of the API dependencies.
    Responsibility: Verifies that the session is taken from the factory and closed, that the catalog and record service come from the state, and that the patient and assignment services are built on session.
    Independence: A fake request with an application state, in-memory database.
"""

from __future__ import annotations  # Defer type annotation evaluation

# region Import

# Standard library
from types import SimpleNamespace

# Third party
import pytest
from sqlalchemy.orm import Session

# Api layer
from api.dependencies import (
    get_assignment_service,
    get_catalog,
    get_patient_service,
    get_record_service,
    get_session,
)

# Business layer
from business.services import AssignmentService, PatientService

# endregion

# region Fixtures


@pytest.fixture(name="record_service")
def fixture_record_service():
    """Provide a fake record service instance."""
    return SimpleNamespace(name="record_service")


@pytest.fixture(name="fake_request")
def fixture_fake_request(api_session_factory, catalog, record_service):
    """Provide an object that looks like a request whose application state is configured."""
    state = SimpleNamespace(
        session_factory=api_session_factory,
        catalog=catalog,
        record_service=record_service,
    )
    return SimpleNamespace(app=SimpleNamespace(state=state))


# endregion

# region Dependency Tests


def test_get_session_yields_a_session_and_closes_it(fake_request):
    """Verify that the dependency yields a session from the factory and then closes it."""
    generator = get_session(fake_request)
    session = next(generator)

    assert isinstance(session, Session)
    with pytest.raises(StopIteration):
        next(generator)


def test_get_catalog_returns_the_state_catalog(fake_request, catalog):
    """Verify that the catalog is the one stored in the application state."""
    assert get_catalog(fake_request) is catalog


def test_get_record_service_returns_the_state_record_service(fake_request, record_service):
    """Verify that the record service is the one stored in the application state."""
    assert get_record_service(fake_request) is record_service


def test_get_patient_service_builds_the_service(session, catalog):
    """Verify that the service is built with the given session and catalog."""
    assert isinstance(get_patient_service(session, catalog), PatientService)


def test_get_assignment_service_builds_the_service(session):
    """Verify that the assignment service is built with the given session."""
    assert isinstance(get_assignment_service(session), AssignmentService)


# endregion