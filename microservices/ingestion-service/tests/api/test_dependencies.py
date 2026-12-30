"""TEST SUITE (UNIT TESTS)
    Description: Tests of the API dependencies.
    Responsibility: Verifies that the session is taken from the factory, rolled back on failure,
    and closed; that seed_service comes from state (or None when absent); that ingestion_service
    comes from state or raises RuntimeError; and that record, patient, and assignment services
    are built bound to the request session.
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
    get_ingestion_service,
    get_patient_service,
    get_record_service,
    get_seed_service,
    get_session,
)

# Business layer
from business.services import AssignmentService, PatientService, RecordService

# endregion

# region Fixtures


@pytest.fixture(name="seed_service")
def fixture_seed_service():
    """Provide a fake catalog seed service instance."""
    return SimpleNamespace(name="seed_service")


@pytest.fixture(name="ingestion_service")
def fixture_ingestion_service():
    """Provide a fake ingestion service instance."""
    return SimpleNamespace(name="ingestion_service")


@pytest.fixture(name="fake_request")
def fixture_fake_request(api_session_factory, seed_service, ingestion_service):
    """Provide an object that looks like a request whose application state is configured."""
    state = SimpleNamespace(
        session_factory=api_session_factory,
        seed_service=seed_service,
        ingestion_service=ingestion_service,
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


def test_get_seed_service_returns_state_service_or_none(fake_request, seed_service):
    """Verify get_seed_service reads state.seed_service and returns None when absent."""
    assert get_seed_service(fake_request) is seed_service

    empty_request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
    assert get_seed_service(empty_request) is None


def test_get_ingestion_service_returns_state_service_or_raises(
    fake_request,
    ingestion_service,
):
    """Verify get_ingestion_service reads state.ingestion_service or raises RuntimeError."""
    assert get_ingestion_service(fake_request) is ingestion_service

    missing_request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
    with pytest.raises(RuntimeError, match="IngestionService is not configured"):
        get_ingestion_service(missing_request)

    none_request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(ingestion_service=None))
    )
    with pytest.raises(RuntimeError, match="IngestionService is not configured"):
        get_ingestion_service(none_request)


def test_get_record_service_builds_the_service_with_session_and_seed_service(
    session,
    seed_service,
):
    """Verify RecordService is wired to a session-bound CatalogRepository and seed_service."""
    service = get_record_service(session, seed_service)

    assert isinstance(service, RecordService)
    assert service._repository._session is session
    assert service._seed_service is seed_service


def test_get_patient_service_builds_the_service_with_session(session):
    """Verify PatientService is wired to patient/catalog repositories and the request session."""
    service = get_patient_service(session)

    assert isinstance(service, PatientService)
    assert service._session is session
    assert service._repository._session is session
    assert service._catalog_repository._session is session


def test_get_assignment_service_builds_the_service_with_session(session):
    """Verify AssignmentService is wired to assignment/patient repositories and the session."""
    service = get_assignment_service(session)

    assert isinstance(service, AssignmentService)
    assert service._session is session
    assert service._patient_repository._session is session
    assert service._assignment_repository._session is session


# endregion
