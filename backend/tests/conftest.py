"""Pytest fixtures providing isolated test databases, TestClient, and multi-tenant helpers."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.cache import reset_cache
from app.core.config import Settings
from app.db.base import Base
from app.db.mixins import attach_sqlite_fk_pragma
from app.db.session import get_db
from app.main import create_app
from app.modules.organization.schemas import OrganizationRegisterRequest
from app.modules.organization.service import OrganizationService


@pytest.fixture()
def test_settings(tmp_path) -> Settings:
    return Settings(
        APP_ENV="test",
        DEBUG=False,
        SECRET_KEY="test-secret-key-for-nexuserp-unit-integration-tests-64chars",
        DATABASE_URL="sqlite://",
        LOCAL_STORAGE_PATH=str(tmp_path / "storage"),
        ENABLE_REDIS=False,
    )


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    attach_sqlite_fk_pragma(engine)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
        session.commit()
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    reset_cache()
    app = create_app(settings_override=test_settings)

    def _override_get_db():
        try:
            yield db_session
            db_session.flush()
        except Exception:
            db_session.rollback()
            raise

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    reset_cache()


def register_and_login(
    client: TestClient,
    *,
    org_code: str = "ACME",
    username: str = "admin_acme",
    email: str = "admin@acme.test",
    password: str = "StrongPass123!",
) -> dict[str, Any]:
    """Helper to register a fresh tenant organization and return login headers + metadata."""
    reg = client.post(
        "/api/v1/organizations/register",
        json=OrganizationRegisterRequest(
            code=org_code,
            name=f"{org_code} Enterprises",
            legal_name=f"{org_code} Enterprises LLC",
            admin_email=email,
            admin_username=username,
            admin_full_name=f"{org_code} Admin",
            admin_password=password,
        ).model_dump(),
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/iam/auth/login",
        json={
            "organization_code": org_code,
            "username_or_email": username,
            "password": password,
        },
    )
    assert login.status_code == 200, login.text
    token_data = login.json()
    return {
        "headers": {"Authorization": f"Bearer {token_data['access_token']}"},
        "token_data": token_data,
        "org_data": reg.json(),
    }


def register_org_direct(
    db: Session,
    *,
    code: str = "DIRECTORG",
    username: str = "direct_admin",
) -> dict[str, Any]:
    """Directly bootstrap an organization in service-layer tests."""
    return OrganizationService(db).register_organization(
        OrganizationRegisterRequest(
            code=code,
            name=f"{code} Corp",
            legal_name=f"{code} Corp Inc.",
            admin_email=f"{username}@{code.lower()}.test",
            admin_username=username,
            admin_full_name="Direct Admin",
            admin_password="StrongPass123!",
        )
    )
