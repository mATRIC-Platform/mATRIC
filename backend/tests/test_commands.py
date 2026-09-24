"""Tests for command dispatch and conflict resolution.

Dispatch validates a command against the agent that will execute it, and the
conflict resolution layer decides whether it may be sent at all. Both matter
because applications act independently and can contradict one another within
the same second.
"""

from datetime import datetime, timedelta

import pytest

from app.database import DatabaseManager
from app.utils.conflict_resolution_layer import ConflictResolutionLayer

COMMANDS = ["turn_on", "turn_off", "set_channel"]


@pytest.fixture
def agent(db_manager):
    """An onboarded agent declaring a small command vocabulary."""
    return db_manager.add_agent(
        "ap-001",
        "hashed",
        {
            "geolocation": {"lat": "51.4545", "long": "-2.5879"},
            "api_url": "http://access-point.example/commands",
            "commands": COMMANDS,
        },
    )


class TestConflictResolutionLayer:
    """The layer decides by recency, without interpreting the command."""

    def test_allows_a_command_when_the_agent_has_no_history(self, db_manager, agent):
        layer = ConflictResolutionLayer()
        assert layer.is_command_allowed("ap-001", db_manager) is True

    def test_refuses_a_second_command_inside_the_cooldown(self, db_manager, agent):
        layer = ConflictResolutionLayer()
        layer.register_command("ap-001", "turn_on", db_manager)
        assert layer.is_command_allowed("ap-001", db_manager) is False

    def test_allows_a_command_once_the_cooldown_has_passed(self, db_manager, agent):
        layer = ConflictResolutionLayer(cooldown_period=timedelta(seconds=0))
        layer.register_command("ap-001", "turn_on", db_manager)
        assert layer.is_command_allowed("ap-001", db_manager) is True

    def test_the_cooldown_applies_per_agent(self, db_manager, agent):
        db_manager.add_agent("ap-002", "hashed", {"commands": COMMANDS})
        layer = ConflictResolutionLayer()
        layer.register_command("ap-001", "turn_on", db_manager)
        assert layer.is_command_allowed("ap-001", db_manager) is False
        assert layer.is_command_allowed("ap-002", db_manager) is True

    def test_a_registered_command_is_recorded_with_a_timestamp(self, db_manager, agent):
        layer = ConflictResolutionLayer()
        layer.register_command("ap-001", "set_channel", db_manager)
        last = db_manager.get_last_command_for_agent("ap-001")
        assert last.command == "set_channel"
        assert isinstance(last.timestamp, datetime)

    def test_the_most_recent_command_is_the_one_considered(self, db_manager, agent):
        layer = ConflictResolutionLayer(cooldown_period=timedelta(seconds=0))
        layer.register_command("ap-001", "turn_on", db_manager)
        layer.register_command("ap-001", "turn_off", db_manager)
        assert db_manager.get_last_command_for_agent("ap-001").command == "turn_off"


@pytest.fixture
def headers(make_user, auth_headers):
    """A token for an ordinary user, which is enough to send a command."""
    return auth_headers(make_user())


class TestSendCommandAuthorisation:
    """Sending a command acts on live hardware, so it is never anonymous."""

    def test_an_anonymous_caller_is_refused(self, client, agent):
        response = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
        )
        assert response.status_code == 401

    def test_nothing_is_recorded_for_a_refused_caller(self, client, db_manager, agent):
        client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
        )
        assert db_manager.get_last_command_for_agent("ap-001") is None

    def test_a_third_party_application_may_send_commands(
        self, client, db_manager, agent
    ):
        db_manager.add_third_party_app("analytics", "key-12345", {"command": True})
        token = client.post(
            "/api/v1/token/",
            params={"login_type": "third_party_app"},
            data={"username": "analytics", "password": "key-12345"},
        ).json()["access_token"]
        response = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200


class TestSendCommand:
    """Dispatch refuses anything the agent cannot execute."""

    def test_dispatches_a_supported_command(self, client, agent, headers):
        response = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
            headers=headers,
        )
        assert response.status_code == 200
        assert "job_number" in response.json()

    def test_each_dispatch_returns_a_distinct_job_number(
        self, client, db_session, agent, headers
    ):
        first = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
            headers=headers,
        ).json()["job_number"]

        # Move the recorded command outside the cooldown so the second is allowed.
        last = DatabaseManager(db_session).get_last_command_for_agent("ap-001")
        last.timestamp = datetime.utcnow() - timedelta(minutes=1)
        db_session.commit()

        second = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_off"},
            headers=headers,
        ).json()["job_number"]

        assert first != second

    def test_refuses_an_unknown_agent(self, client, headers):
        response = client.post(
            "/api/v1/send_command",
            params={"agent_id": "nonexistent", "command": "turn_on"},
            headers=headers,
        )
        assert response.status_code == 404

    def test_refuses_an_agent_with_no_commands_configured(
        self, client, db_manager, headers
    ):
        db_manager.add_agent("ap-bare", "hashed", {"geolocation": {}})
        response = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-bare", "command": "turn_on"},
            headers=headers,
        )
        assert response.status_code == 400
        assert "no commands configured" in response.json()["detail"]

    def test_refuses_a_command_the_agent_did_not_declare(self, client, agent, headers):
        response = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "self_destruct"},
            headers=headers,
        )
        assert response.status_code == 400
        assert "not supported" in response.json()["detail"]

    def test_refuses_a_second_command_inside_the_cooldown(self, client, agent, headers):
        first = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
            headers=headers,
        )
        assert first.status_code == 200

        second = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_off"},
            headers=headers,
        )
        assert second.status_code == 409
        assert "recently sent" in second.json()["detail"]

    def test_a_refused_command_is_not_recorded(
        self, client, db_manager, agent, headers
    ):
        client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
            headers=headers,
        )
        client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_off"},
            headers=headers,
        )
        assert db_manager.get_last_command_for_agent("ap-001").command == "turn_on"

    def test_validation_happens_before_the_cooldown_is_consulted(
        self, client, agent, headers
    ):
        """An unsupported command should be refused as unsupported, not as a conflict."""
        client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "turn_on"},
            headers=headers,
        )
        response = client.post(
            "/api/v1/send_command",
            params={"agent_id": "ap-001", "command": "self_destruct"},
            headers=headers,
        )
        assert response.status_code == 400
