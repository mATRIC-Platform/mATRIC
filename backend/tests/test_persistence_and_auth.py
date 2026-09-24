"""Tests for the data access layer and the authentication manager.

These exercise the two modules that every route depends on, including the
paths that the route tests never happen to reach: update and delete methods,
the third party application helpers, and the token validation branches.
"""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException

from app.auth import auth_manager
from app.config import settings


class TestUserPersistence:
    """Users are created, amended and removed through the manager."""

    def test_a_user_is_stored_and_found_again(self, db_manager):
        db_manager.add_user("someone@example.com", "hashed", ["user"])
        assert db_manager.get_user("someone@example.com") is not None

    def test_an_unknown_user_is_not_found(self, db_manager):
        assert db_manager.get_user("nobody@example.com") is None

    def test_a_password_can_be_changed(self, db_manager):
        db_manager.add_user("someone@example.com", "hashed", ["user"])
        db_manager.update_user("someone@example.com", password_hash="replacement")
        assert db_manager.get_user("someone@example.com").password_hash == "replacement"

    def test_roles_can_be_changed(self, db_manager):
        db_manager.add_user("someone@example.com", "hashed", ["user"])
        db_manager.update_user("someone@example.com", roles=["admin"])
        assert "admin" in db_manager.get_user("someone@example.com").roles

    def test_updating_an_unknown_user_returns_nothing(self, db_manager):
        assert db_manager.update_user("nobody@example.com", password_hash="x") is None

    def test_a_user_can_be_deleted(self, db_manager):
        db_manager.add_user("someone@example.com", "hashed", ["user"])
        db_manager.delete_user("someone@example.com")
        assert db_manager.get_user("someone@example.com") is None

    def test_every_user_can_be_listed(self, db_manager):
        db_manager.add_user("one@example.com", "hashed", ["user"])
        db_manager.add_user("two@example.com", "hashed", ["admin"])
        assert len(db_manager.get_all_users()) == 2


class TestAgentPersistence:
    """Agents carry a configuration and an onboarding state."""

    def test_an_agent_is_stored_and_found_again(self, db_manager):
        db_manager.add_agent("ap-001", "hashed", {"commands": ["turn_on"]})
        assert db_manager.get_agent("ap-001") is not None

    def test_an_agent_can_be_found_by_its_identifier(self, db_manager):
        db_manager.add_agent("ap-001", "hashed", {"commands": []})
        assert db_manager.get_agent_by_username("ap-001") is not None

    def test_a_configuration_can_be_changed(self, db_manager):
        db_manager.add_agent("ap-001", "hashed", {"commands": ["turn_on"]})
        db_manager.update_agent("ap-001", configuration={"commands": ["turn_off"]})
        assert db_manager.get_agent("ap-001").configuration["commands"] == ["turn_off"]

    def test_updating_an_unknown_agent_returns_nothing(self, db_manager):
        assert db_manager.update_agent("nonexistent", configuration={}) is None

    def test_an_agent_can_be_deleted(self, db_manager):
        db_manager.add_agent("ap-001", "hashed", {"commands": []})
        db_manager.delete_agent("ap-001")
        assert db_manager.get_agent("ap-001") is None

    def test_deleting_an_unknown_agent_reports_failure(self, db_manager):
        assert db_manager.delete_agent("nonexistent") is False


class TestThirdPartyAppPersistence:
    """Applications hold an API key and a permission set."""

    def test_an_application_is_stored_and_found_again(self, db_manager):
        db_manager.add_third_party_app("analytics", "key", {"read": True})
        assert db_manager.get_third_party_app("analytics") is not None

    def test_an_api_key_can_be_changed(self, db_manager):
        db_manager.add_third_party_app("analytics", "key", {"read": True})
        db_manager.update_third_party_app("analytics", api_key="replacement")
        assert db_manager.get_third_party_app("analytics").api_key == "replacement"

    def test_permissions_can_be_changed(self, db_manager):
        db_manager.add_third_party_app("analytics", "key", {"read": True})
        db_manager.update_third_party_app("analytics", permissions={"read": False})
        assert db_manager.get_third_party_app("analytics").permissions == {
            "read": False
        }

    def test_updating_an_unknown_application_returns_nothing(self, db_manager):
        assert db_manager.update_third_party_app("nonexistent", api_key="x") is None

    def test_an_application_can_be_deleted(self, db_manager):
        db_manager.add_third_party_app("analytics", "key", {"read": True})
        assert db_manager.delete_third_party_app("analytics") is True
        assert db_manager.get_third_party_app("analytics") is None

    def test_deleting_an_unknown_application_reports_failure(self, db_manager):
        assert db_manager.delete_third_party_app("nonexistent") is False

    def test_every_application_can_be_listed(self, db_manager):
        db_manager.add_third_party_app("one", "key", {})
        db_manager.add_third_party_app("two", "key", {})
        assert len(db_manager.get_all_third_party_apps()) == 2


class TestCommandPersistence:
    """Commands are recorded so that conflicts can be judged by recency."""

    def test_no_command_is_reported_for_an_agent_with_no_history(self, db_manager):
        assert db_manager.get_last_command_for_agent("ap-001") is None

    def test_the_most_recent_command_is_returned(self, db_manager):
        db_manager.add_agent("ap-001", "hashed", {"commands": []})
        db_manager.save_command_for_agent("ap-001", "turn_on")
        db_manager.save_command_for_agent("ap-001", "turn_off")
        assert db_manager.get_last_command_for_agent("ap-001").command == "turn_off"


class TestPasswordHandling:
    """Passwords are stored as hashes and compared, never held in the clear."""

    def test_a_hash_does_not_reveal_the_password(self):
        hashed = auth_manager.hash_password("testing1234")
        assert hashed != "testing1234"

    def test_the_same_password_hashes_differently_each_time(self):
        assert auth_manager.hash_password("testing1234") != auth_manager.hash_password(
            "testing1234"
        )

    def test_the_correct_password_verifies(self):
        hashed = auth_manager.hash_password("testing1234")
        assert auth_manager.verify_password("testing1234", hashed) is True

    def test_the_wrong_password_does_not_verify(self):
        hashed = auth_manager.hash_password("testing1234")
        assert auth_manager.verify_password("wrong-password", hashed) is False


class TestTokenCreation:
    """Tokens carry a subject and an expiry, and are signed."""

    def test_a_token_carries_its_subject(self):
        token = auth_manager.create_access_token(data={"sub": "someone@example.com"})
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload["sub"] == "someone@example.com"

    def test_a_token_without_a_subject_is_refused(self):
        with pytest.raises(ValueError):
            auth_manager.create_access_token(data={"scope": "user"})

    def test_a_requested_lifetime_is_honoured(self):
        token = auth_manager.create_access_token(
            data={"sub": "someone@example.com"}, expires_delta=timedelta(minutes=30)
        )
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        expiry = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        remaining = expiry - datetime.now(timezone.utc)
        assert timedelta(minutes=25) < remaining <= timedelta(minutes=31)

    def test_additional_claims_are_carried(self):
        token = auth_manager.create_access_token(
            data={"sub": "someone@example.com", "scope": "third_party_app"}
        )
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload["scope"] == "third_party_app"


class TestUserAuthentication:
    """Authentication compares a presented password against the stored hash."""

    def test_correct_credentials_return_the_user(self, db_manager):
        db_manager.add_user(
            "someone@example.com", auth_manager.hash_password("testing1234"), ["user"]
        )
        user = auth_manager.authenticate_user(
            "someone@example.com", "testing1234", db_manager
        )
        assert user is not None

    def test_an_incorrect_password_returns_nothing(self, db_manager):
        db_manager.add_user(
            "someone@example.com", auth_manager.hash_password("testing1234"), ["user"]
        )
        assert (
            auth_manager.authenticate_user(
                "someone@example.com", "wrong-password", db_manager
            )
            is None
        )

    def test_an_unknown_user_returns_nothing(self, db_manager):
        assert (
            auth_manager.authenticate_user(
                "nobody@example.com", "testing1234", db_manager
            )
            is None
        )


class TestApplicationAuthentication:
    """Applications present an API key rather than a password."""

    def test_the_correct_key_returns_the_application(self, db_manager):
        db_manager.add_third_party_app("analytics", "key-12345", {"read": True})
        assert (
            auth_manager.authenticate_third_party_app(
                "analytics", "key-12345", db_manager
            )
            is not None
        )

    def test_the_wrong_key_returns_nothing(self, db_manager):
        db_manager.add_third_party_app("analytics", "key-12345", {"read": True})
        assert (
            auth_manager.authenticate_third_party_app(
                "analytics", "wrong-key", db_manager
            )
            is None
        )

    def test_an_unknown_application_returns_nothing(self, db_manager):
        assert (
            auth_manager.authenticate_third_party_app(
                "nonexistent", "key-12345", db_manager
            )
            is None
        )

    def test_a_valid_token_resolves_to_the_application(self, db_manager):
        db_manager.add_third_party_app("analytics", "key-12345", {"read": True})
        token = auth_manager.create_access_token(
            data={"sub": "analytics", "scope": "third_party_app"}
        )
        app = auth_manager.get_current_third_party_app(token, db_manager)
        assert app.app_name == "analytics"

    def test_a_token_naming_an_unknown_application_is_refused(self, db_manager):
        token = auth_manager.create_access_token(
            data={"sub": "nonexistent", "scope": "third_party_app"}
        )
        with pytest.raises(HTTPException) as raised:
            auth_manager.get_current_third_party_app(token, db_manager)
        assert raised.value.status_code == 401

    def test_a_token_signed_with_the_wrong_key_is_refused(self, db_manager):
        db_manager.add_third_party_app("analytics", "key-12345", {"read": True})
        forged = jwt.encode(
            {"sub": "analytics", "scope": "third_party_app"},
            "not-the-signing-key-padded-to-32-bytes-long",
            algorithm=settings.jwt_algorithm,
        )
        with pytest.raises(HTTPException) as raised:
            auth_manager.get_current_third_party_app(forged, db_manager)
        assert raised.value.status_code == 401


class TestExpiredTokens:
    """An expired token is refused wherever it is presented."""

    def test_an_expired_token_is_refused_by_the_api(self, client, make_user):
        make_user()
        expired = auth_manager.create_access_token(
            data={"sub": "user@example.com", "scope": "user"},
            expires_delta=timedelta(minutes=-5),
        )
        response = client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {expired}"}
        )
        assert response.status_code == 401
