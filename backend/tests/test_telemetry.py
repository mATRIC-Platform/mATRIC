"""Tests for telemetry ingestion and the queued data endpoints.

These routes accept work rather than performing it: the response confirms that
a message was queued, and the result of the work arrives later through a
callback. The tests therefore assert on authorisation and on what was
published, not on stored telemetry.
"""

import json

CONFIGURATION = {
    "geolocation": {"lat": "51.4545", "long": "-2.5879"},
    "api_url": "http://access-point.example/commands",
    "commands": ["turn_on"],
}


def _agent_token(client, make_admin, auth_headers, ap_id="ap-001"):
    """Register an agent and authenticate as it, returning its header."""
    admin_headers = auth_headers(make_admin())
    client.post(
        "/api/v1/agents/",
        headers=admin_headers,
        json={
            "ap_id": ap_id,
            "password": "agent-password",
            "configuration": CONFIGURATION,
        },
    )
    response = client.post(
        "/api/v1/token/",
        params={"login_type": "agent"},
        data={"username": ap_id, "password": "agent-password"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


class TestTelemetryIngestion:
    """Only an authenticated agent may post telemetry."""

    def test_an_agent_can_post_an_update(
        self, client, make_admin, auth_headers, published
    ):
        headers = _agent_token(client, make_admin, auth_headers)
        response = client.post(
            "/api/v1/agent_update/update",
            headers=headers,
            json={"ap_id": "ap-001", "payload": {"throughput": 120.5, "clients": 4}},
        )
        assert response.status_code == 200

    def test_posting_an_update_queues_the_payload(
        self, client, make_admin, auth_headers, published
    ):
        headers = _agent_token(client, make_admin, auth_headers)
        client.post(
            "/api/v1/agent_update/update",
            headers=headers,
            json={"ap_id": "ap-001", "payload": {"throughput": 120.5}},
        )
        messages = published()
        assert messages, "nothing was published to the broker"
        bodies = [json.loads(body) for _, body in messages if body]
        assert any("ap-001" in json.dumps(body) for body in bodies)

    def test_an_update_refuses_anonymous_callers(self, client):
        response = client.post(
            "/api/v1/agent_update/update",
            json={"ap_id": "ap-001", "payload": {"throughput": 120.5}},
        )
        assert response.status_code == 401

    def test_a_user_token_cannot_post_telemetry(
        self, client, make_user, auth_headers
    ):
        headers = auth_headers(make_user())
        response = client.post(
            "/api/v1/agent_update/update",
            headers=headers,
            json={"ap_id": "ap-001", "payload": {"throughput": 120.5}},
        )
        assert response.status_code == 401


class TestAgentDetailsRequest:
    """Applications and users may ask for the active agents."""

    def test_an_authenticated_user_can_request_agent_details(
        self, client, make_user, auth_headers, published
    ):
        headers = auth_headers(make_user())
        response = client.post(
            "/api/v1/agent_details/request_all_agents_details", headers=headers
        )
        assert response.status_code == 200

    def test_requesting_agent_details_queues_the_work(
        self, client, make_user, auth_headers, published
    ):
        headers = auth_headers(make_user())
        client.post("/api/v1/agent_details/request_all_agents_details", headers=headers)
        assert published(), "nothing was published to the broker"

    def test_requesting_agent_details_refuses_anonymous_callers(self, client):
        response = client.post("/api/v1/agent_details/request_all_agents_details")
        assert response.status_code == 401


class TestAgentDataRequest:
    """Historical data is requested for one agent over one window."""

    def test_an_authenticated_user_can_request_agent_data(
        self, client, make_user, auth_headers, published
    ):
        headers = auth_headers(make_user())
        response = client.post(
            "/api/v1/agent_data/request_agent_data",
            headers=headers,
            params={
                "agent_id": "ap-001",
                "start_time": "2026-01-01T00:00:00",
                "end_time": "2026-01-02T00:00:00",
            },
        )
        assert response.status_code == 200

    def test_requesting_agent_data_refuses_anonymous_callers(self, client):
        response = client.post(
            "/api/v1/agent_data/request_agent_data",
            params={
                "agent_id": "ap-001",
                "start_time": "2026-01-01T00:00:00",
                "end_time": "2026-01-02T00:00:00",
            },
        )
        assert response.status_code == 401

    def test_a_missing_time_range_is_refused(self, client, make_user, auth_headers):
        headers = auth_headers(make_user())
        response = client.post(
            "/api/v1/agent_data/request_agent_data",
            headers=headers,
            params={"agent_id": "ap-001"},
        )
        assert response.status_code == 422


class TestMetrics:
    """The dashboard reads through the metrics endpoints, which require a user."""

    def test_agent_details_refuses_anonymous_callers(self, client):
        assert client.get("/api/v1/metrics/agent_details").status_code == 401

    def test_agent_data_refuses_anonymous_callers(self, client):
        response = client.get(
            "/api/v1/metrics/agent_data", params={"ap_id": "ap-001", "minutes": 60}
        )
        assert response.status_code == 401