"""Pytest fixtures providing isolated test databases, socket-free ASGI TestClient, and tenant helpers."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Generator
from typing import Any

import anyio.to_thread
import httpx
import pytest
from fastapi import FastAPI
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


async def _inline_run_sync(func, *args, **kwargs):
    return func(*args)


class _InlineASGILoop(asyncio.AbstractEventLoop):
    """Minimal socket-free event loop for deterministic in-process ASGI testing."""

    def __init__(self) -> None:
        self._ready: list[asyncio.Handle] = []
        self._debug = False
        self._task_factory = None

    def get_task_factory(self):
        return self._task_factory

    def set_task_factory(self, factory) -> None:
        self._task_factory = factory

    def get_debug(self) -> bool:
        return False

    def is_running(self) -> bool:
        return True

    def is_closed(self) -> bool:
        return False

    def call_soon(self, callback, *args, context=None):
        handle = asyncio.Handle(callback, args, self, context)
        self._ready.append(handle)
        return handle

    def call_soon_threadsafe(self, callback, *args, context=None):
        return self.call_soon(callback, *args, context=context)

    def create_future(self):
        return asyncio.Future(loop=self)

    def create_task(self, coro, *, name=None, context=None):
        if self._task_factory is not None:
            return self._task_factory(self, coro, context=context)
        return asyncio.Task(coro, loop=self, name=name, context=context)

    def time(self) -> float:
        return time.monotonic()

    def call_later(self, delay, callback, *args, context=None):
        return self.call_soon(callback, *args, context=context)

    def call_exception_handler(self, context) -> None:
        pass

    def run_until_complete(self, future):
        asyncio._set_running_loop(self)
        task = asyncio.ensure_future(future, loop=self)
        try:
            while not task.done():
                if not self._ready:
                    break
                handle = self._ready.pop(0)
                if not handle._cancelled:
                    handle._run()
        finally:
            asyncio._set_running_loop(None)
        return task.result()


class InProcessASGIClient:
    """Synchronous HTTP test client driving FastAPI ASGI transport directly without sockets."""

    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self._loop = _InlineASGILoop()

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        anyio.to_thread.run_sync = _inline_run_sync

        async def _dispatch() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://testserver",
            ) as async_client:
                return await async_client.request(method, url, **kwargs)

        return self._loop.run_until_complete(_dispatch())

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def put(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("PUT", url, **kwargs)

    def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("DELETE", url, **kwargs)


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
def client(db_session: Session, test_settings: Settings) -> Generator[InProcessASGIClient, None, None]:
    reset_cache()
    app = create_app(settings_override=test_settings)

    def _override_get_db():
        try:
            yield db_session
            db_session.commit()
        except Exception:
            db_session.rollback()
            raise

    app.dependency_overrides[get_db] = _override_get_db
    yield InProcessASGIClient(app)
    app.dependency_overrides.clear()
    reset_cache()


def register_and_login(
    client: InProcessASGIClient,
    *,
    org_code: str = "ACME",
    username: str = "admin_acme",
    email: str = "admin@acme.example.com",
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
            admin_email=f"{username}@{code.lower()}.example.com",
            admin_username=username,
            admin_full_name="Direct Admin",
            admin_password="StrongPass123!",
        )
    )
