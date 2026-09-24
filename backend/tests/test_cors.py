"""Tests for cross origin request handling.

Which browser origins may call the API is read from configuration rather
than fixed in code. These tests confirm that a listed origin is allowed,
an unlisted one is not, and an empty setting allows none.
"""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient


def _client_with_origins(origins: str) -> TestClient:
    """Build a client against an app configured with the given origins.

    The middleware reads the setting when the application is created, so the
    module is reloaded under a patched setting rather than patched afterwards.
    """
    import importlib

    from app import config, main

    with patch.object(config.settings, "backend_cors_origins", origins):
        importlib.reload(main)
        return TestClient(main.app)


@pytest.fixture(autouse=True)
def restore_app():
    """Reload the application module after each test so others are unaffected."""
    yield
    import importlib

    from app import main

    importlib.reload(main)


def test_a_listed_origin_is_allowed():
    client = _client_with_origins("https://demo.example.com")
    response = client.options(
        "/api/v1/users/signup",
        headers={
            "Origin": "https://demo.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert (
        response.headers.get("access-control-allow-origin")
        == "https://demo.example.com"
    )


def test_an_unlisted_origin_is_refused():
    client = _client_with_origins("https://demo.example.com")
    response = client.options(
        "/api/v1/users/signup",
        headers={
            "Origin": "https://elsewhere.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_several_origins_may_be_listed():
    client = _client_with_origins("https://one.example.com, https://two.example.com")
    for origin in ("https://one.example.com", "https://two.example.com"):
        response = client.options(
            "/api/v1/users/signup",
            headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
        )
        assert response.headers.get("access-control-allow-origin") == origin


def test_an_empty_setting_allows_no_origin():
    client = _client_with_origins("")
    response = client.options(
        "/api/v1/users/signup",
        headers={
            "Origin": "https://demo.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_surrounding_whitespace_in_the_list_is_ignored():
    client = _client_with_origins("  https://demo.example.com  ")
    response = client.options(
        "/api/v1/users/signup",
        headers={
            "Origin": "https://demo.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert (
        response.headers.get("access-control-allow-origin")
        == "https://demo.example.com"
    )
