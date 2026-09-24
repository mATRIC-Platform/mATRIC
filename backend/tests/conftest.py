"""Shared test fixtures for the mATRIC backend.

The application is written against PostgreSQL and RabbitMQ, and several route
modules open a broker connection when they are imported. Tests should not need
either service running, so this module prepares an isolated environment before
the application is imported:

* required settings are placed in the environment
* the broker connection is replaced with a stub
* the database is an in memory SQLite database created fresh for each test
* the get_db dependency is redirected at that database

Import order matters here. Everything up to and including the broker stub must
happen before app.main is imported, which is why those steps run at module
level rather than inside a fixture.
"""

import os
import sqlite3
import uuid
from unittest.mock import MagicMock

import pytest

# Settings are read when app.config is first imported and the class rejects
# anything it does not declare, so the environment is populated first.
os.environ.setdefault("POSTGRES_USERNAME", "postgres")
os.environ.setdefault("POSTGRES_PASSWORD", "testing")
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_NAME", "test")
os.environ.setdefault(
    "JWT_SECRET_KEY", "testing-only-not-a-real-key-padded-to-32-bytes"
)
os.environ.setdefault("ADMIN_EMAIL", "admin@example.com")
os.environ.setdefault("RABBITMQ_HOST", "localhost")
os.environ.setdefault("RABBITMQ_PORT", "5672")
os.environ.setdefault("RABBITMQ_VHOST", "test")
os.environ.setdefault("RABBITMQ_QUEUE", "test")
os.environ.setdefault("RABBITMQ_USER", "guest")
os.environ.setdefault("RABBITMQ_PASSWORD", "guest")
os.environ.setdefault("SMTP_HOST", "")
os.environ.setdefault("CALLBACK_TOKEN", "testing-callback-token")
# These two have malformed defaults in config.py: backend_cors_origins is
# annotated as a string but defaults to a list, and influxdb_token has a
# trailing comma that makes its default a tuple. A deployment never notices
# because the environment supplies both, and tests supply them for the same
# reason.
os.environ.setdefault("BACKEND_CORS_ORIGINS", "")
os.environ.setdefault("INFLUXDB_TOKEN", "testing-only-not-a-real-token")

# Route modules construct a publisher at import time, which would otherwise
# open a real connection. The stub behaves like an open connection, because the
# publisher refuses to send when it believes the channel is closed, and it
# records what was published so tests can assert on it.
import pika  # noqa: E402

BROKER_CHANNEL = MagicMock()
BROKER_CHANNEL.is_closed = False
BROKER_CONNECTION = MagicMock()
BROKER_CONNECTION.is_closed = False
BROKER_CONNECTION.channel.return_value = BROKER_CHANNEL

pika.BlockingConnection = MagicMock(return_value=BROKER_CONNECTION)

# SQLite cannot bind a UUID object, and the models use PostgreSQL UUID columns
# with uuid4 defaults, so values are adapted to text on the way in.
sqlite3.register_adapter(uuid.UUID, str)

# The roles column is a String, but add_user passes a list and relies on the
# PostgreSQL driver rendering it as an array literal, which is why roles read
# back as "{admin}" and why the role checks are substring tests. SQLite does
# not adapt lists, so the same representation is produced here to keep test
# behaviour identical to a deployment.
sqlite3.register_adapter(
    list, lambda values: "{" + ",".join(str(v) for v in values) + "}"
)

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.dialects.postgresql import UUID  # noqa: E402
from sqlalchemy.ext.compiler import compiles  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402


@compiles(UUID, "sqlite")
def _compile_uuid_for_sqlite(_type, _compiler, **_kw):
    """Render PostgreSQL UUID columns as text when the dialect is SQLite."""
    return "CHAR(36)"


from fastapi.testclient import TestClient  # noqa: E402

from app.auth import auth_manager  # noqa: E402
from app.database import DatabaseManager  # noqa: E402
from app.dependencies import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture
def db_session():
    """An empty in memory database, discarded when the test ends.

    A single connection is shared through StaticPool so that the application
    and the test see the same database, which an in memory SQLite database
    would not otherwise guarantee.
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(db_session):
    """A test client whose requests use the in memory database."""

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def db_manager(db_session):
    """The application's own data access layer, bound to the test database."""
    return DatabaseManager(db_session)


@pytest.fixture
def make_user(db_manager):
    """Create a user directly, bypassing the API.

    Returns the username and password so that the caller can authenticate as
    that user afterwards.
    """

    def _make_user(username="user@example.com", password="testing1234", roles=None):
        password_hash = auth_manager.hash_password(password)
        db_manager.add_user(username, password_hash, roles or ["user"])
        return {"username": username, "password": password}

    return _make_user


@pytest.fixture
def make_admin(make_user):
    """Create a user holding the administrator role."""

    def _make_admin(username="admin@example.com", password="testing1234"):
        return make_user(username=username, password=password, roles=["admin"])

    return _make_admin


@pytest.fixture
def published():
    """Messages published to the broker during a test.

    Returns a callable giving the list of (routing_key, body) pairs recorded by
    the broker stub, so a test can assert that work was queued.
    """
    BROKER_CHANNEL.basic_publish.reset_mock()

    def _published():
        return [
            (call.kwargs.get("routing_key"), call.kwargs.get("body"))
            for call in BROKER_CHANNEL.basic_publish.call_args_list
        ]

    return _published


@pytest.fixture
def callback_headers():
    """The header a subscriber sends when posting a result back.

    The value is read from the application's settings rather than fixed, so
    the tests pass whether the token comes from this file or from a real .env.
    """
    from app.config import settings

    return {"X-Callback-Token": settings.callback_token}


@pytest.fixture
def auth_headers(client):
    """Authenticate as the given user and return the Authorization header."""

    def _auth_headers(credentials, login_type="user"):
        response = client.post(
            "/api/v1/token/",
            params={"login_type": login_type},
            data={
                "username": credentials["username"],
                "password": credentials["password"],
            },
        )
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _auth_headers
