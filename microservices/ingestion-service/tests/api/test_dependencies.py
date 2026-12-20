"""TEST SUITE (UNIT TESTS)
    Description: Tests of the API dependencies.
    Responsibility: Verifies that the session is taken from the factory, rolled back on failure,
    and closed; that catalog and record service come from state; and that patient and assignment
    services are built bound to the request session.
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


def test_get_session_rolls_back_and_reraises_on_exception(fake_request, monkeypatch):
    """Verify that an exception inside the request rolls back the session and propagates."""
    generator = get_session(fake_request)
    session = next(generator)

    rolled_back = False
    original_rollback = session.rollback

    def test_rollback():
        nonlocal rolled_back
        rolled_back = True
        original_rollback()

    monkeypatch.setattr(session, "rollback", test_rollback)

    with pytest.raises(RuntimeError, match="boom"):
        generator.throw(RuntimeError("boom"))

    assert rolled_back is True


def test_get_catalog_returns_the_state_catalog(fake_request, catalog):
    """Verify that the catalog is the one stored in the application state."""
    assert get_catalog(fake_request) is catalog


def test_get_record_service_returns_the_state_record_service(fake_request, record_service):
    """Verify that the record service is the one stored in the application state."""
    assert get_record_service(fake_request) is record_service


def test_get_patient_service_builds_the_service_with_session(session, catalog):
    """Verify that the patient service is built with the given session and catalog."""
    service = get_patient_service(session, catalog)

    assert isinstance(service, PatientService)
    assert service._session is session
    assert service._catalog is catalog


def test_get_assignment_service_builds_the_service_with_session(session):
    """Verify that the assignment service is built with the given session."""
    service = get_assignment_service(session)

    assert isinstance(service, AssignmentService)
    assert service._session is session
    assert service._patient_repository._session is session
    assert service._assignment_repository._session is session


# endregion