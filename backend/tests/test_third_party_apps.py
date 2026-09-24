"""Tests for third party applications and token issuance.

Applications are the consumers of the platform: they read telemetry and send
commands. Registering one is administrative, and the token endpoint is the
single door through which users, agents and applications all enter.
"""

PERMISSIONS = {"read": True, "command": True}


class TestThirdPartyAppRegistration:
    """Registration and management are restricted to administrators."""

    def test_an_administrator_can_register_an_application(
        self, client, make_admin, auth_headers
    ):
        headers = auth_headers(make_admin())
        response = client.post(
            "/api/v1/third_party_apps/",
            headers=headers,
            json={
                "app_name": "analytics",
                "api_key": "key-12345",
                "permissions": PERMISSIONS,
            },
        )
        assert response.status_code == 200
        assert response.json()["app_name"] == "analytics"

    def test_registration_refuses_anonymous_callers(self, client):
        response = client.post(
            "/api/v1/third_party_apps/",
            json={
                "app_name": "analytics",
                "api_key": "key-12345",
                "permissions": PERMISSIONS,
            },
        )
        assert response.status_code == 401

    def test_registration_refuses_standard_users(self, client, make_user, auth_headers):
        headers = auth_headers(make_user())
        response = client.post(
            "/api/v1/third_party_apps/",
            headers=headers,
            json={
                "app_name": "analytics",
                "api_key": "key-12345",
                "permissions": PERMISSIONS,
            },
        )
        assert response.status_code == 403

    def test_reading_an_application_refuses_standard_users(
        self, client, make_user, make_admin, auth_headers, db_manager
    ):
        db_manager.add_third_party_app("analytics", "key-12345", PERMISSIONS)
        headers = auth_headers(make_user())
        response = client.get("/api/v1/third_party_apps/analytics", headers=headers)
        assert response.status_code == 403

    def test_an_administrator_can_read_an_application(
        self, client, make_admin, auth_headers, db_manager
    ):
        db_manager.add_third_party_app("analytics", "key-12345", PERMISSIONS)
        headers = auth_headers(make_admin())
        response = client.get("/api/v1/third_party_apps/analytics", headers=headers)
        assert response.status_code == 200
        assert response.json()["api_key"] == "key-12345"

    def test_reading_an_unknown_application_returns_not_found(
        self, client, make_admin, auth_headers
    ):
        headers = auth_headers(make_admin())
        response = client.get("/api/v1/third_party_apps/nonexistent", headers=headers)
        assert response.status_code == 404

    def test_an_administrator_can_delete_an_application(
        self, client, make_admin, auth_headers, db_manager
    ):
        db_manager.add_third_party_app("analytics", "key-12345", PERMISSIONS)
        headers = auth_headers(make_admin())
        response = client.delete("/api/v1/third_party_apps/analytics", headers=headers)
        assert response.status_code == 200
        assert db_manager.get_third_party_app("analytics") is None


class TestTokenEndpoint:
    """Every caller authenticates here, distinguished by login type."""

    def test_a_user_receives_a_token_and_its_lifetime(self, client, make_user):
        credentials = make_user()
        response = client.post(
            "/api/v1/token/",
            params={"login_type": "user"},
            data={
                "username": credentials["username"],
                "password": credentials["password"],
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["token_type"].lower() == "bearer"
        assert body["expires_in"] > 0

    def test_the_wrong_password_is_refused(self, client, make_user):
        credentials = make_user()
        response = client.post(
            "/api/v1/token/",
            params={"login_type": "user"},
            data={"username": credentials["username"], "password": "wrong-password"},
        )
        assert response.status_code == 401

    def test_an_unknown_username_is_refused(self, client):
        response = client.post(
            "/api/v1/token/",
            params={"login_type": "user"},
            data={"username": "nobody@example.com", "password": "testing1234"},
        )
        assert response.status_code == 401

    def test_a_missing_login_type_is_refused(self, client, make_user):
        credentials = make_user()
        response = client.post(
            "/api/v1/token/",
            data={
                "username": credentials["username"],
                "password": credentials["password"],
            },
        )
        assert response.status_code == 422

    def test_an_application_can_authenticate_with_its_api_key(
        self, client, db_manager
    ):
        db_manager.add_third_party_app("analytics", "key-12345", PERMISSIONS)
        response = client.post(
            "/api/v1/token/",
            params={"login_type": "third_party_app"},
            data={"username": "analytics", "password": "key-12345"},
        )
        assert response.status_code == 200
        assert "access_token" in response.json()

    def test_an_application_with_the_wrong_key_is_refused(self, client, db_manager):
        db_manager.add_third_party_app("analytics", "key-12345", PERMISSIONS)
        response = client.post(
            "/api/v1/token/",
            params={"login_type": "third_party_app"},
            data={"username": "analytics", "password": "wrong-key"},
        )
        assert response.status_code == 401

    def test_a_token_is_rejected_by_endpoints_after_tampering(
        self, client, make_user, auth_headers
    ):
        credentials = make_user()
        headers = auth_headers(credentials)
        token = headers["Authorization"].split(" ", 1)[1]

        # Alter the payload segment. The final character of the signature is a
        # poor choice for this: it carries only the leftover bits of the base64
        # encoding, so several characters decode to the same signature bytes.
        header, payload, signature = token.split(".")
        altered = payload[:-2] + ("A" if payload[-2] != "A" else "B") + payload[-1]
        tampered = f"Bearer {header}.{altered}.{signature}"

        response = client.get("/api/v1/users/me", headers={"Authorization": tampered})
        assert response.status_code == 401

    def test_a_missing_token_is_refused(self, client, make_user):
        make_user()
        assert client.get("/api/v1/users/me").status_code == 401