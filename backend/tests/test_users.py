"""Tests for user registration, authorisation and password recovery.

These cover the behaviour that protects the platform: which callers may create
privileged accounts, which endpoints refuse anonymous access, and whether a
password reset token can be reused after it has served its purpose.
"""

from unittest.mock import patch

import jwt

from app.config import settings


def signup_body(username, password):
    """A complete registration, as the sign up form sends it."""
    return {
        "username": username,
        "password": password,
        "first_name": "Ada",
        "last_name": "Lovelace",
        "country": "United Kingdom",
        "phone": "+44 117 000 0000",
        "organisation": "University of Bristol",
    }


def _issued_reset_token(mock_mailer):
    """Return the token passed to the mailer by the recovery endpoint."""
    assert mock_mailer.called, "no reset email was sent"
    return mock_mailer.call_args.args[1]


class TestBootstrap:
    """The /users/public endpoint creates the first administrator, once."""

    def test_creates_a_user_with_the_requested_roles_when_no_admin_exists(self, client):
        response = client.post(
            "/api/v1/users/public",
            json={
                "username": "first@example.com",
                "password": "testing1234",
                "roles": ["admin"],
            },
        )
        assert response.status_code == 200
        assert response.json()["username"] == "first@example.com"

    def test_locks_itself_once_an_admin_exists(self, client, make_admin):
        make_admin()
        response = client.post(
            "/api/v1/users/public",
            json={
                "username": "second@example.com",
                "password": "testing1234",
                "roles": ["admin"],
            },
        )
        assert response.status_code == 403
        assert "initial setup" in response.json()["detail"]

    def test_remains_open_while_only_standard_users_exist(self, client, make_user):
        make_user(username="ordinary@example.com")
        response = client.post(
            "/api/v1/users/public",
            json={
                "username": "first@example.com",
                "password": "testing1234",
                "roles": ["admin"],
            },
        )
        assert response.status_code == 200

    def test_rejects_a_username_that_already_exists(self, client, make_user):
        make_user(username="taken@example.com")
        response = client.post(
            "/api/v1/users/public",
            json={
                "username": "taken@example.com",
                "password": "testing1234",
                "roles": ["admin"],
            },
        )
        assert response.status_code == 400


class TestSignup:
    """Public registration never grants privileges."""

    def test_registers_a_standard_user(self, client):
        response = client.post(
            "/api/v1/users/signup",
            json=signup_body("new@example.com", "testing1234"),
        )
        assert response.status_code == 200
        assert "user" in response.json()["roles"]

    def test_ignores_any_roles_supplied_by_the_caller(self, client):
        response = client.post(
            "/api/v1/users/signup",
            json={
                **signup_body("sneaky@example.com", "testing1234"),
                "roles": ["admin"],
            },
        )
        assert response.status_code == 200
        assert "admin" not in response.json()["roles"]

    def test_rejects_a_username_that_already_exists(self, client, make_user):
        make_user(username="taken@example.com")
        response = client.post(
            "/api/v1/users/signup",
            json=signup_body("taken@example.com", "testing1234"),
        )
        assert response.status_code == 400

    def test_rejects_a_username_that_is_not_an_email_address(self, client):
        response = client.post(
            "/api/v1/users/signup",
            json=signup_body("not-an-email", "testing1234"),
        )
        assert response.status_code == 422

    def test_the_registered_user_can_authenticate(self, client, auth_headers):
        client.post(
            "/api/v1/users/signup",
            json=signup_body("new@example.com", "testing1234"),
        )
        headers = auth_headers(
            {"username": "new@example.com", "password": "testing1234"}
        )
        response = client.get("/api/v1/users/me", headers=headers)
        assert response.status_code == 200


class TestUserEndpointAuthorisation:
    """Listing and reading users is not available to anonymous callers."""

    def test_listing_users_refuses_anonymous_callers(self, client, make_user):
        make_user()
        assert client.get("/api/v1/users/").status_code == 401

    def test_listing_users_refuses_standard_users(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        response = client.get("/api/v1/users/", headers=auth_headers(credentials))
        assert response.status_code == 403

    def test_listing_users_allows_administrators(
        self, client, make_admin, auth_headers
    ):
        credentials = make_admin()
        response = client.get("/api/v1/users/", headers=auth_headers(credentials))
        assert response.status_code == 200
        assert len(response.json()) == 1

    def test_reading_a_user_refuses_anonymous_callers(self, client, make_user):
        credentials = make_user()
        response = client.get(f"/api/v1/users/{credentials['username']}")
        assert response.status_code == 401

    def test_reading_a_user_allows_authenticated_callers(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        response = client.get(
            f"/api/v1/users/{credentials['username']}",
            headers=auth_headers(credentials),
        )
        assert response.status_code == 200


class TestPasswordRecovery:
    """Recovery must not disclose who has an account, and tokens must expire."""

    def test_the_response_is_the_same_for_a_known_and_an_unknown_address(
        self, client, make_user
    ):
        make_user(username="known@example.com")
        with patch("app.routes.users.send_reset_password_email"):
            known = client.post(
                "/api/v1/users/password-recovery",
                json={"username": "known@example.com"},
            )
        unknown = client.post(
            "/api/v1/users/password-recovery",
            json={"username": "unknown@example.com"},
        )
        assert known.status_code == unknown.status_code == 200
        assert known.json() == unknown.json()

    def test_no_email_is_sent_for_an_unknown_address(self, client):
        with patch("app.routes.users.send_reset_password_email") as mailer:
            client.post(
                "/api/v1/users/password-recovery",
                json={"username": "unknown@example.com"},
            )
        assert not mailer.called

    def test_the_token_states_its_purpose(self, client, make_user):
        credentials = make_user()
        with patch("app.routes.users.send_reset_password_email") as mailer:
            client.post(
                "/api/v1/users/password-recovery",
                json={"username": credentials["username"]},
            )
        payload = jwt.decode(
            _issued_reset_token(mailer),
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        assert payload["purpose"] == "password_reset"
        assert payload["sub"] == credentials["username"]

    def test_a_valid_token_changes_the_password(self, client, make_user, auth_headers):
        credentials = make_user()
        with patch("app.routes.users.send_reset_password_email") as mailer:
            client.post(
                "/api/v1/users/password-recovery",
                json={"username": credentials["username"]},
            )
        response = client.post(
            "/api/v1/users/reset-password",
            json={
                "token": _issued_reset_token(mailer),
                "new_password": "replacement1234",
            },
        )
        assert response.status_code == 200

        headers = auth_headers(
            {"username": credentials["username"], "password": "replacement1234"}
        )
        assert client.get("/api/v1/users/me", headers=headers).status_code == 200

    def test_a_token_cannot_be_used_twice(self, client, make_user):
        credentials = make_user()
        with patch("app.routes.users.send_reset_password_email") as mailer:
            client.post(
                "/api/v1/users/password-recovery",
                json={"username": credentials["username"]},
            )
        token = _issued_reset_token(mailer)

        first = client.post(
            "/api/v1/users/reset-password",
            json={"token": token, "new_password": "replacement1234"},
        )
        assert first.status_code == 200

        second = client.post(
            "/api/v1/users/reset-password",
            json={"token": token, "new_password": "another1234"},
        )
        assert second.status_code == 400

    def test_an_old_password_stops_working_after_a_reset(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        with patch("app.routes.users.send_reset_password_email") as mailer:
            client.post(
                "/api/v1/users/password-recovery",
                json={"username": credentials["username"]},
            )
        client.post(
            "/api/v1/users/reset-password",
            json={
                "token": _issued_reset_token(mailer),
                "new_password": "replacement1234",
            },
        )
        response = client.post(
            "/api/v1/token/",
            params={"login_type": "user"},
            data={
                "username": credentials["username"],
                "password": credentials["password"],
            },
        )
        assert response.status_code == 401

    def test_a_login_token_is_refused_as_a_reset_token(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        headers = auth_headers(credentials)
        login_token = headers["Authorization"].split(" ", 1)[1]
        response = client.post(
            "/api/v1/users/reset-password",
            json={"token": login_token, "new_password": "replacement1234"},
        )
        assert response.status_code == 400

    def test_a_forged_token_is_refused(self, client, make_user):
        make_user()
        forged = jwt.encode(
            {
                "sub": "user@example.com",
                "purpose": "password_reset",
                "fingerprint": "anything",
            },
            "not-the-signing-key-padded-to-32-bytes-long",
            algorithm=settings.jwt_algorithm,
        )
        response = client.post(
            "/api/v1/users/reset-password",
            json={"token": forged, "new_password": "replacement1234"},
        )
        assert response.status_code == 400

    def test_a_short_password_is_refused(self, client, make_user):
        credentials = make_user()
        with patch("app.routes.users.send_reset_password_email") as mailer:
            client.post(
                "/api/v1/users/password-recovery",
                json={"username": credentials["username"]},
            )
        response = client.post(
            "/api/v1/users/reset-password",
            json={"token": _issued_reset_token(mailer), "new_password": "short"},
        )
        assert response.status_code == 400
        assert "8 characters" in response.json()["detail"]


class TestProfile:
    """Registration records who the person is, and they may amend it later."""

    def test_the_profile_is_stored_at_registration(self, client, auth_headers):
        client.post(
            "/api/v1/users/signup", json=signup_body("ada@example.com", "testing1234")
        )
        response = client.get(
            "/api/v1/users/me",
            headers=auth_headers(
                {"username": "ada@example.com", "password": "testing1234"}
            ),
        )
        body = response.json()
        assert body["first_name"] == "Ada"
        assert body["last_name"] == "Lovelace"
        assert body["country"] == "United Kingdom"
        assert body["organisation"] == "University of Bristol"
        assert body["created_at"] is not None

    def test_the_optional_fields_may_be_left_out(self, client):
        body = signup_body("ada@example.com", "testing1234")
        del body["phone"]
        del body["organisation"]
        assert client.post("/api/v1/users/signup", json=body).status_code == 200

    def test_the_required_fields_may_not(self, client):
        body = signup_body("ada@example.com", "testing1234")
        del body["first_name"]
        assert client.post("/api/v1/users/signup", json=body).status_code == 422

    def test_a_user_can_amend_their_own_profile(self, client, make_user, auth_headers):
        headers = auth_headers(make_user())
        response = client.patch(
            "/api/v1/users/me",
            headers=headers,
            json={"organisation": "Somewhere else", "phone": "+44 117 111 1111"},
        )
        assert response.status_code == 200
        assert response.json()["organisation"] == "Somewhere else"

    def test_amending_leaves_unmentioned_fields_alone(self, client, auth_headers):
        client.post(
            "/api/v1/users/signup", json=signup_body("ada@example.com", "testing1234")
        )
        headers = auth_headers(
            {"username": "ada@example.com", "password": "testing1234"}
        )
        client.patch(
            "/api/v1/users/me", headers=headers, json={"phone": "+44 117 222 2222"}
        )
        body = client.get("/api/v1/users/me", headers=headers).json()
        assert body["first_name"] == "Ada"
        assert body["phone"] == "+44 117 222 2222"

    def test_the_address_and_roles_cannot_be_changed_this_way(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        headers = auth_headers(credentials)
        client.patch(
            "/api/v1/users/me",
            headers=headers,
            json={"username": "other@example.com", "roles": ["admin"]},
        )
        body = client.get("/api/v1/users/me", headers=headers).json()
        assert body["username"] == credentials["username"]
        assert "admin" not in body["roles"]

    def test_amending_refuses_anonymous_callers(self, client):
        assert client.patch("/api/v1/users/me", json={"phone": "x"}).status_code == 401


class TestChangePassword:
    """A user changes their own password by proving they know the current one."""

    def test_the_password_is_changed_when_the_current_one_is_right(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        headers = auth_headers(credentials)
        response = client.patch(
            "/api/v1/users/me/password",
            headers=headers,
            json={
                "current_password": credentials["password"],
                "new_password": "replacement1234",
            },
        )
        assert response.status_code == 200
        assert auth_headers(
            {"username": credentials["username"], "password": "replacement1234"}
        )

    def test_the_wrong_current_password_is_refused(
        self, client, make_user, auth_headers
    ):
        headers = auth_headers(make_user())
        response = client.patch(
            "/api/v1/users/me/password",
            headers=headers,
            json={"current_password": "wrong", "new_password": "replacement1234"},
        )
        assert response.status_code == 400

    def test_a_short_new_password_is_refused(self, client, make_user, auth_headers):
        credentials = make_user()
        response = client.patch(
            "/api/v1/users/me/password",
            headers=auth_headers(credentials),
            json={"current_password": credentials["password"], "new_password": "short"},
        )
        assert response.status_code == 422

    def test_the_same_password_again_is_refused(self, client, make_user, auth_headers):
        credentials = make_user()
        response = client.patch(
            "/api/v1/users/me/password",
            headers=auth_headers(credentials),
            json={
                "current_password": credentials["password"],
                "new_password": credentials["password"],
            },
        )
        assert response.status_code == 400


class TestAccountExpiry:
    """A deployment may require accounts to be renewed after a period."""

    def _login(self, client, credentials):
        return client.post(
            "/api/v1/token/",
            params={"login_type": "user"},
            data={
                "username": credentials["username"],
                "password": credentials["password"],
            },
        )

    def _age(self, db_manager, username, days):
        from datetime import datetime, timedelta, timezone

        user = db_manager.get_user(username)
        user.created_at = datetime.now(timezone.utc) - timedelta(days=days)
        db_manager.db.commit()

    def test_expiry_is_off_unless_configured(self, client, make_user, db_manager):
        credentials = make_user()
        self._age(db_manager, credentials["username"], 800)
        assert self._login(client, credentials).status_code == 200

    def test_an_old_account_is_refused_when_expiry_is_configured(
        self, client, make_user, db_manager
    ):
        from app.routes import token as token_module

        credentials = make_user()
        self._age(db_manager, credentials["username"], 400)
        with patch.object(token_module.settings, "account_expiry_days", 365):
            response = self._login(client, credentials)
        assert response.status_code == 403
        assert "expired" in response.json()["detail"]

    def test_a_recent_account_is_admitted(self, client, make_user, db_manager):
        from app.routes import token as token_module

        credentials = make_user()
        self._age(db_manager, credentials["username"], 30)
        with patch.object(token_module.settings, "account_expiry_days", 365):
            assert self._login(client, credentials).status_code == 200

    def test_administrators_never_expire(self, client, make_admin, db_manager):
        from app.routes import token as token_module

        credentials = make_admin()
        self._age(db_manager, credentials["username"], 800)
        with patch.object(token_module.settings, "account_expiry_days", 365):
            assert self._login(client, credentials).status_code == 200


class TestDisablingAndRenewal:
    """An administrator disables, re enables or renews an account; nothing is deleted."""

    def _login(self, client, credentials):
        return client.post(
            "/api/v1/token/",
            params={"login_type": "user"},
            data={
                "username": credentials["username"],
                "password": credentials["password"],
            },
        )

    def test_a_disabled_account_cannot_log_in(
        self, client, make_user, make_admin, auth_headers
    ):
        credentials = make_user()
        admin = auth_headers(make_admin())
        response = client.put(
            f"/api/v1/users/{credentials['username']}",
            headers=admin,
            json={"is_active": False},
        )
        assert response.status_code == 200
        assert response.json()["is_active"] is False
        refused = self._login(client, credentials)
        assert refused.status_code == 403
        assert "disabled" in refused.json()["detail"]

    def test_disabling_deletes_nothing(
        self, client, make_user, make_admin, auth_headers, db_manager
    ):
        credentials = make_user()
        client.put(
            f"/api/v1/users/{credentials['username']}",
            headers=auth_headers(make_admin()),
            json={"is_active": False},
        )
        assert db_manager.get_user(credentials["username"]) is not None

    def test_a_disabled_account_can_be_enabled_again(
        self, client, make_user, make_admin, auth_headers
    ):
        credentials = make_user()
        admin = auth_headers(make_admin())
        client.put(
            f"/api/v1/users/{credentials['username']}",
            headers=admin,
            json={"is_active": False},
        )
        client.put(
            f"/api/v1/users/{credentials['username']}",
            headers=admin,
            json={"is_active": True},
        )
        assert self._login(client, credentials).status_code == 200

    def test_renewal_lets_an_expired_account_log_in_again(
        self, client, make_user, make_admin, auth_headers, db_manager
    ):
        from datetime import datetime, timedelta, timezone

        from app.routes import token as token_module

        credentials = make_user()
        user = db_manager.get_user(credentials["username"])
        user.created_at = datetime.now(timezone.utc) - timedelta(days=400)
        db_manager.db.commit()
        with patch.object(token_module.settings, "account_expiry_days", 365):
            assert self._login(client, credentials).status_code == 403
            client.put(
                f"/api/v1/users/{credentials['username']}",
                headers=auth_headers(make_admin()),
                json={"renew": True},
            )
            assert self._login(client, credentials).status_code == 200

    def test_a_standard_user_cannot_disable_anyone(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        other = make_user(username="other@example.com")
        response = client.put(
            f"/api/v1/users/{other['username']}",
            headers=auth_headers(credentials),
            json={"is_active": False},
        )
        assert response.status_code == 403

    def test_an_administrator_can_change_roles_without_a_password(
        self, client, make_user, make_admin, auth_headers
    ):
        credentials = make_user()
        response = client.put(
            f"/api/v1/users/{credentials['username']}",
            headers=auth_headers(make_admin()),
            json={"roles": ["admin"]},
        )
        assert response.status_code == 200
        assert "admin" in response.json()["roles"]


class TestListShowsStatus:
    """The administrator's list carries the same shape as the profile, including status."""

    def test_the_list_carries_names_and_status(
        self, client, make_user, make_admin, auth_headers
    ):
        make_user()
        response = client.get("/api/v1/users/", headers=auth_headers(make_admin()))
        assert response.status_code == 200
        for user in response.json():
            assert user["is_active"] is True
            assert "first_name" in user

    def test_a_disabled_account_shows_as_such(
        self, client, make_user, make_admin, auth_headers
    ):
        credentials = make_user()
        admin = auth_headers(make_admin())
        client.put(
            f"/api/v1/users/{credentials['username']}",
            headers=admin,
            json={"is_active": False},
        )
        listed = {
            u["username"]: u for u in client.get("/api/v1/users/", headers=admin).json()
        }
        assert listed[credentials["username"]]["is_active"] is False
