"""Tests for agent registration and management.

Agents are how the platform reaches access points, so registering one is a
privileged act: the credentials issued at registration are what allow a device
to post telemetry and receive commands.
"""

CONFIGURATION = {
    "geolocation": {"lat": "51.4545", "long": "-2.5879"},
    "api_url": "http://access-point.example/commands",
    "commands": ["turn_on", "turn_off"],
}


class TestAgentRegistration:
    """Only administrators may register an agent through the managed endpoint."""

    def test_an_administrator_can_register_an_agent(
        self, client, make_admin, auth_headers
    ):
        headers = auth_headers(make_admin())
        response = client.post(
            "/api/v1/agents/",
            headers=headers,
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        assert response.status_code == 200
        assert response.json()["ap_id"] == "ap-001"

    def test_registration_refuses_anonymous_callers(self, client):
        response = client.post(
            "/api/v1/agents/",
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        assert response.status_code == 401

    def test_registration_refuses_standard_users(self, client, make_user, auth_headers):
        headers = auth_headers(make_user())
        response = client.post(
            "/api/v1/agents/",
            headers=headers,
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        assert response.status_code == 403

    def test_an_identifier_cannot_be_registered_twice(
        self, client, make_admin, auth_headers, db_manager
    ):
        db_manager.add_agent("ap-001", "hashed", CONFIGURATION)
        headers = auth_headers(make_admin())
        response = client.post(
            "/api/v1/agents/",
            headers=headers,
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        assert response.status_code == 400

    def test_the_password_is_stored_as_a_hash(
        self, client, make_admin, auth_headers, db_manager
    ):
        headers = auth_headers(make_admin())
        client.post(
            "/api/v1/agents/",
            headers=headers,
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        stored = db_manager.get_agent("ap-001")
        assert stored.password_hash != "agent-password"


class TestAgentRetrieval:
    """Reading and changing an agent requires authentication."""

    def test_an_authenticated_caller_can_read_an_agent(
        self, client, make_user, auth_headers, db_manager
    ):
        db_manager.add_agent("ap-001", "hashed", CONFIGURATION)
        headers = auth_headers(make_user())
        response = client.get("/api/v1/agents/ap-001", headers=headers)
        assert response.status_code == 200
        assert response.json()["configuration"]["commands"] == ["turn_on", "turn_off"]

    def test_reading_an_agent_refuses_anonymous_callers(self, client, db_manager):
        db_manager.add_agent("ap-001", "hashed", CONFIGURATION)
        assert client.get("/api/v1/agents/ap-001").status_code == 401

    def test_reading_an_unknown_agent_returns_not_found(
        self, client, make_user, auth_headers
    ):
        headers = auth_headers(make_user())
        response = client.get("/api/v1/agents/nonexistent", headers=headers)
        assert response.status_code == 404


class TestAgentUpdateAndDeletion:
    """Configuration changes and removal are administrative acts."""

    def test_an_administrator_can_change_the_configuration(
        self, client, make_admin, auth_headers, db_manager
    ):
        db_manager.add_agent("ap-001", "hashed", CONFIGURATION)
        headers = auth_headers(make_admin())
        revised = dict(CONFIGURATION, commands=["turn_on"])
        response = client.put(
            "/api/v1/agents/ap-001",
            headers=headers,
            json={"configuration": revised},
        )
        assert response.status_code == 200
        assert response.json()["configuration"]["commands"] == ["turn_on"]

    def test_updating_an_agent_refuses_anonymous_callers(self, client, db_manager):
        db_manager.add_agent("ap-001", "hashed", CONFIGURATION)
        response = client.put(
            "/api/v1/agents/ap-001", json={"configuration": CONFIGURATION}
        )
        assert response.status_code == 401

    def test_an_administrator_can_delete_an_agent(
        self, client, make_admin, auth_headers, db_manager
    ):
        db_manager.add_agent("ap-001", "hashed", CONFIGURATION)
        headers = auth_headers(make_admin())
        response = client.delete("/api/v1/agents/ap-001", headers=headers)
        assert response.status_code == 200
        assert db_manager.get_agent("ap-001") is None

    def test_deleting_an_agent_refuses_anonymous_callers(self, client, db_manager):
        db_manager.add_agent("ap-001", "hashed", CONFIGURATION)
        assert client.delete("/api/v1/agents/ap-001").status_code == 401


class TestAgentAuthentication:
    """An agent authenticates with the credentials issued at registration."""

    def test_a_registered_agent_can_obtain_a_token(
        self, client, make_admin, auth_headers, db_manager
    ):
        headers = auth_headers(make_admin())
        client.post(
            "/api/v1/agents/",
            headers=headers,
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        assert db_manager.get_agent("ap-001").onboard is False

        response = client.post(
            "/api/v1/token/",
            params={"login_type": "agent"},
            data={"username": "ap-001", "password": "agent-password"},
        )
        assert response.status_code == 200
        assert "access_token" in response.json()

    def test_the_first_authentication_onboards_the_agent(
        self, client, make_admin, auth_headers, db_manager
    ):
        headers = auth_headers(make_admin())
        client.post(
            "/api/v1/agents/",
            headers=headers,
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        client.post(
            "/api/v1/token/",
            params={"login_type": "agent"},
            data={"username": "ap-001", "password": "agent-password"},
        )
        assert db_manager.get_agent("ap-001").onboard is True

    def test_the_wrong_password_is_refused(self, client, make_admin, auth_headers):
        headers = auth_headers(make_admin())
        client.post(
            "/api/v1/agents/",
            headers=headers,
            json={
                "ap_id": "ap-001",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        response = client.post(
            "/api/v1/token/",
            params={"login_type": "agent"},
            data={"username": "ap-001", "password": "wrong-password"},
        )
        assert response.status_code == 401


class TestNoPublicAgentRegistration:
    """Agents are registered by administrators only.

    An unauthenticated registration endpoint once existed at /agents/public,
    which let anyone on the network create an agent identity. It has been
    removed, and this test ensures it stays removed.
    """

    def test_the_public_endpoint_does_not_exist(self, client):
        response = client.post(
            "/api/v1/agents/public",
            json={
                "ap_id": "ap-rogue",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        assert response.status_code in (404, 405)

    def test_nothing_was_registered_by_the_attempt(self, client, db_manager):
        client.post(
            "/api/v1/agents/public",
            json={
                "ap_id": "ap-rogue",
                "password": "agent-password",
                "configuration": CONFIGURATION,
            },
        )
        assert db_manager.get_agent("ap-rogue") is None
