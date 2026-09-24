"""Tests for behaviour that protects a deployment rather than a user.

Each of these guards a change made after a fault was found in operation: an
internal error reaching a browser, a short signing key accepted silently, a
broker that had to be running before the application could import its routes.
"""

from unittest.mock import MagicMock, patch

import pytest


class TestErrorsDoNotLeakInternals:
    """A failure inside the platform is reported, not described, to the caller."""

    def test_a_storage_failure_on_metrics_gives_a_fixed_message(
        self, client, make_user, auth_headers
    ):
        from app.routes import metrics

        reader = MagicMock()
        reader.query_agent_data.side_effect = RuntimeError(
            "unauthorized: token abc123 rejected by http://influxdb:8086"
        )
        with patch.object(metrics, "InfluxDBReader", return_value=reader):
            response = client.get(
                "/api/v1/metrics/agent_data",
                headers=auth_headers(make_user()),
                params={"agent": "ap-001"},
            )

        assert response.status_code == 500
        assert "abc123" not in response.text
        assert "influxdb" not in response.text
        assert response.json()["detail"] == "The metrics query failed"

    def test_a_queue_failure_on_command_gives_a_fixed_message(
        self, client, make_user, auth_headers, db_manager
    ):
        from app.routes import send_command

        db_manager.add_agent("ap-001", "hashed", {"commands": ["turn_on"]})
        with patch.object(
            send_command.publisher,
            "publish",
            side_effect=RuntimeError("amqp://guest:guest@mq refused"),
        ):
            response = client.post(
                "/api/v1/send_command",
                headers=auth_headers(make_user()),
                params={"agent_id": "ap-001", "command": "turn_on"},
            )

        assert response.status_code == 500
        assert "guest" not in response.text
        assert response.json()["detail"] == "The command could not be queued"


class TestSigningKeyLength:
    """A short HS256 key is refused at startup rather than warned about per request."""

    def test_a_short_key_is_refused(self):
        from app.config import Settings

        with pytest.raises(ValueError, match="at least 32 bytes"):
            Settings(jwt_secret_key="short", admin_email="admin@example.com")

    def test_a_long_enough_key_is_accepted(self):
        from app.config import Settings

        settings = Settings(jwt_secret_key="x" * 32, admin_email="admin@example.com")
        assert settings.jwt_secret_key == "x" * 32


class TestPublisherConnectsLazily:
    """Constructing a publisher must not touch the broker; publishing does."""

    def test_construction_opens_no_connection(self):
        from app.rabbitmq.rabbitmq_publisher import RabbitMQPublisher

        with patch(
            "app.rabbitmq.rabbitmq_connection.pika.BlockingConnection"
        ) as connect:
            RabbitMQPublisher()
        connect.assert_not_called()

    def test_the_first_publish_opens_the_connection(self):
        from app.rabbitmq.rabbitmq_publisher import RabbitMQPublisher

        channel = MagicMock()
        channel.is_closed = False
        connection = MagicMock()
        connection.is_closed = False
        connection.channel.return_value = channel
        with patch(
            "app.rabbitmq.rabbitmq_connection.pika.BlockingConnection",
            return_value=connection,
        ) as connect:
            publisher = RabbitMQPublisher()
            publisher.publish("a_queue", {"value": 1})
            publisher.publish("a_queue", {"value": 2})

        connect.assert_called_once()
        assert channel.basic_publish.call_count == 2

    def test_a_closed_channel_is_reopened_on_the_next_publish(self):
        from app.rabbitmq.rabbitmq_publisher import RabbitMQPublisher

        channel = MagicMock()
        channel.is_closed = False
        connection = MagicMock()
        connection.is_closed = False
        connection.channel.return_value = channel
        with patch(
            "app.rabbitmq.rabbitmq_connection.pika.BlockingConnection",
            return_value=connection,
        ):
            publisher = RabbitMQPublisher()
            publisher.publish("a_queue", {"value": 1})
            channel.is_closed = True
            publisher.publish("a_queue", {"value": 2})

        assert connection.channel.call_count == 2

    def test_a_failed_publish_does_not_poison_the_next_one(self):
        from app.rabbitmq.rabbitmq_publisher import RabbitMQPublisher

        channel = MagicMock()
        channel.is_closed = False
        channel.basic_publish.side_effect = [RuntimeError("broker gone"), None]
        connection = MagicMock()
        connection.is_closed = False
        connection.channel.return_value = channel
        with patch(
            "app.rabbitmq.rabbitmq_connection.pika.BlockingConnection",
            return_value=connection,
        ):
            publisher = RabbitMQPublisher()
            with pytest.raises(RuntimeError):
                publisher.publish("a_queue", {"value": 1})
            publisher.publish("a_queue", {"value": 2})

        assert channel.basic_publish.call_count == 2


class TestEmulatorCallbackIsMounted:
    """The emulator callback has its own handler at its own path.

    It used to share the agent details handler, which queues a result for a
    job nobody has asked about; the emulator handler refuses one instead.
    """

    def test_an_unknown_job_is_refused_rather_than_queued(
        self, client, callback_headers
    ):
        response = client.post(
            "/api/v1/callback/emulator",
            headers=callback_headers,
            params={"job_number": "job-nobody-is-waiting-for", "status": "done"},
            json={"detail": "finished"},
        )
        assert response.status_code == 404
        assert "WebSocket connection not found" in response.json()["detail"]


class TestReferenceShowsRealSecurity:
    """The API reference marks as public only the operations that are public."""

    def test_public_operations_carry_no_security_requirement(self, client):
        schema = client.get("/api/v1/openapi.json").json()
        for path in (
            "/api/v1/users/public",
            "/api/v1/users/signup",
            "/api/v1/users/password-recovery",
            "/api/v1/users/reset-password",
            "/api/v1/token/",
        ):
            assert schema["paths"][path]["post"].get("security") == [], path

    def test_callback_operations_declare_the_callback_token(self, client):
        schema = client.get("/api/v1/openapi.json").json()
        assert "CallbackToken" in schema["components"]["securitySchemes"]
        assert (
            schema["components"]["securitySchemes"]["CallbackToken"]["name"]
            == "X-Callback-Token"
        )
        for path in (
            "/api/v1/callback/agent_data",
            "/api/v1/callback/agent_details",
            "/api/v1/callback/emulator",
        ):
            assert schema["paths"][path]["post"]["security"] == [
                {"CallbackToken": []}
            ], path

    def test_protected_operations_keep_the_requirement(self, client):
        schema = client.get("/api/v1/openapi.json").json()
        assert (
            "security" not in schema["paths"]["/api/v1/send_command"]["post"]
            or schema["paths"]["/api/v1/send_command"]["post"]["security"] != []
        )
        assert schema["security"] == [{"BearerAuth": []}]


class TestCallbacksRequireTheSharedToken:
    """Results may be posted only by something holding the callback token."""

    @pytest.mark.parametrize(
        "path",
        [
            "/api/v1/callback/agent_data",
            "/api/v1/callback/agent_details",
            "/api/v1/callback/emulator",
        ],
    )
    def test_a_post_without_the_token_is_refused(self, client, path):
        response = client.post(
            path, params={"job_number": "job-1", "status": "done"}, json=[{"value": 1}]
        )
        assert response.status_code == 401

    @pytest.mark.parametrize(
        "path",
        [
            "/api/v1/callback/agent_data",
            "/api/v1/callback/agent_details",
            "/api/v1/callback/emulator",
        ],
    )
    def test_a_post_with_the_wrong_token_is_refused(self, client, path):
        response = client.post(
            path,
            params={"job_number": "job-1", "status": "done"},
            headers={"X-Callback-Token": "not-the-token"},
            json=[{"value": 1}],
        )
        assert response.status_code == 401

    def test_a_refused_post_queues_nothing(self, client):
        from app.routes import agent_details_callback as module

        module.pending_messages.pop("job-refused", None)
        client.post(
            "/api/v1/callback/agent_details",
            params={"job_number": "job-refused"},
            headers={"X-Callback-Token": "not-the-token"},
            json=[{"ap_id": "ap-001"}],
        )
        assert "job-refused" not in module.pending_messages

    def test_an_unconfigured_deployment_refuses_all_callbacks(
        self, client, callback_headers
    ):
        from app.utils import callback_auth

        with patch.object(callback_auth.settings, "callback_token", ""):
            response = client.post(
                "/api/v1/callback/agent_data",
                params={"job_number": "job-1"},
                headers=callback_headers,
                json=[{"value": 1}],
            )
        assert response.status_code == 503

    def test_the_sender_presents_the_token(self):
        from app.utils import http_callback

        with patch.object(http_callback, "requests") as requests:
            requests.post.return_value = MagicMock(
                json=MagicMock(return_value={"status": "ok"})
            )
            http_callback.send_callback(
                "job-1", "http://backend/api/v1/callback/agent_data", [{"value": 1}]
            )

        from app.config import settings

        headers = requests.post.call_args.kwargs["headers"]
        assert headers["X-Callback-Token"] == settings.callback_token
        assert headers["X-Callback-Token"]
