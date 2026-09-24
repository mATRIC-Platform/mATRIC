"""Tests for the callback path and outgoing email.

Queued work returns its result through a callback endpoint, which relays it to
the websocket client waiting under the job number. The mailer is the other
outward facing utility, and its most important behaviour is what it does when
no mail server is configured.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.utils.websocket_manager import WebSocketManager


@pytest.fixture
def socket():
    """A stand in for a connected websocket."""
    ws = MagicMock()
    ws.send_json = AsyncMock()
    return ws


class TestWebSocketManager:
    """Job numbers are the thread tying a request to the client awaiting it."""

    @pytest.mark.asyncio
    async def test_a_registered_job_is_reported_as_connected(self, socket):
        manager = WebSocketManager()
        await manager.connect("job-1", socket)
        assert manager.is_connected("job-1") is True

    @pytest.mark.asyncio
    async def test_an_unknown_job_is_not_connected(self):
        manager = WebSocketManager()
        assert manager.is_connected("job-1") is False

    @pytest.mark.asyncio
    async def test_disconnecting_removes_the_job(self, socket):
        manager = WebSocketManager()
        await manager.connect("job-1", socket)
        await manager.disconnect("job-1")
        assert manager.is_connected("job-1") is False

    @pytest.mark.asyncio
    async def test_a_message_reaches_the_registered_socket(self, socket):
        manager = WebSocketManager()
        await manager.connect("job-1", socket)
        await manager.send_message("job-1", {"value": 1})
        socket.send_json.assert_awaited_once_with({"value": 1})

    @pytest.mark.asyncio
    async def test_sending_to_an_unknown_job_raises(self):
        manager = WebSocketManager()
        with pytest.raises(RuntimeError):
            await manager.send_message("job-1", {"value": 1})

    @pytest.mark.asyncio
    async def test_a_failed_send_unregisters_the_socket(self, socket):
        manager = WebSocketManager()
        socket.send_json.side_effect = ConnectionError("socket gone")
        await manager.connect("job-1", socket)
        with pytest.raises(ConnectionError):
            await manager.send_message("job-1", {"value": 1})
        assert manager.is_connected("job-1") is False

    @pytest.mark.asyncio
    async def test_reconnecting_replaces_the_previous_socket(self, socket):
        manager = WebSocketManager()
        replacement = MagicMock()
        replacement.send_json = AsyncMock()
        await manager.connect("job-1", socket)
        await manager.connect("job-1", replacement)
        await manager.send_message("job-1", {"value": 1})
        replacement.send_json.assert_awaited_once()
        socket.send_json.assert_not_awaited()


class TestAgentDataCallback:
    """Results are refused when nobody is waiting for them."""

    def test_a_callback_without_a_listener_returns_not_found(
        self, client, callback_headers
    ):
        response = client.post(
            "/api/v1/callback/agent_data",
            headers=callback_headers,
            params={"job_number": "job-nobody-is-waiting-for"},
            json=[{"value": 1}],
        )
        assert response.status_code == 404

    def test_a_callback_reaches_a_waiting_listener(self, client, callback_headers):
        from app.routes import agent_data_callback as module

        with patch.object(
            module.ws_manager, "is_connected", return_value=True
        ), patch.object(module.ws_manager, "send_message", new=AsyncMock()) as send:
            response = client.post(
                "/api/v1/callback/agent_data",
                headers=callback_headers,
                params={"job_number": "job-1"},
                json=[{"value": 1}, {"value": 2}],
            )

        assert response.status_code == 200
        assert response.json()["data_length"] == 2
        send.assert_awaited_once()

    def test_a_failed_relay_is_reported(self, client, callback_headers):
        from app.routes import agent_data_callback as module

        with patch.object(
            module.ws_manager, "is_connected", return_value=True
        ), patch.object(
            module.ws_manager,
            "send_message",
            new=AsyncMock(side_effect=ConnectionError("socket gone")),
        ):
            response = client.post(
                "/api/v1/callback/agent_data",
                headers=callback_headers,
                params={"job_number": "job-1"},
                json=[{"value": 1}],
            )

        assert response.status_code == 500


class TestAgentDetailsCallback:
    """Details are held for a client that has not connected yet.

    This differs from the data callback, which refuses a result when nobody is
    waiting. Here the result is queued under the job number and delivered when
    the websocket connects, which avoids losing a fast result to a slow client.
    """

    def test_a_result_is_queued_when_no_client_has_connected(
        self, client, callback_headers
    ):
        from app.routes import agent_details_callback as module

        module.pending_messages.pop("job-1", None)
        response = client.post(
            "/api/v1/callback/agent_details",
            headers=callback_headers,
            params={"job_number": "job-1"},
            json=[{"ap_id": "ap-001"}],
        )
        assert response.status_code == 200
        assert module.pending_messages.get("job-1") == [{"ap_id": "ap-001"}]
        module.pending_messages.pop("job-1", None)

    def test_a_result_is_delivered_when_a_client_is_waiting(
        self, client, callback_headers
    ):
        from app.routes import agent_details_callback as module

        with patch.object(
            module.ws_manager, "is_connected", return_value=True
        ), patch.object(module.ws_manager, "send_message", new=AsyncMock()) as send:
            response = client.post(
                "/api/v1/callback/agent_details",
                headers=callback_headers,
                params={"job_number": "job-2"},
                json=[{"ap_id": "ap-001"}],
            )

        assert response.status_code == 200
        assert response.json()["status"] == "delivered"
        send.assert_awaited_once()
        assert "job-2" not in module.pending_messages

    def test_a_body_that_is_not_a_list_is_refused(self, client, callback_headers):
        response = client.post(
            "/api/v1/callback/agent_details",
            headers=callback_headers,
            params={"job_number": "job-3"},
            json={"ap_id": "ap-001"},
        )
        assert response.status_code == 422


class TestMailer:
    """Email must never break a request, however the mail server behaves."""

    def test_sending_is_skipped_when_no_host_is_configured(self):
        from app.utils import mailer

        with patch.object(mailer.settings, "smtp_host", ""):
            sent = mailer.send_email("someone@example.com", "Subject", "<p>Body</p>")
        assert sent is False

    def test_a_message_is_sent_when_a_host_is_configured(self):
        from app.utils import mailer

        with patch.object(
            mailer.settings, "smtp_host", "mail.example.com"
        ), patch.object(mailer.settings, "smtp_user", ""), patch(
            "smtplib.SMTP"
        ) as smtp:
            sent = mailer.send_email("someone@example.com", "Subject", "<p>Body</p>")

        assert sent is True
        smtp.assert_called_once()

    def test_a_failure_to_send_is_reported_rather_than_raised(self):
        from app.utils import mailer

        with patch.object(mailer.settings, "smtp_host", "mail.example.com"), patch(
            "smtplib.SMTP", side_effect=OSError("connection refused")
        ):
            sent = mailer.send_email("someone@example.com", "Subject", "<p>Body</p>")

        assert sent is False

    def test_the_reset_email_contains_a_link_carrying_the_token(self):
        from app.utils import mailer

        with patch.object(mailer, "send_email", return_value=True) as send:
            mailer.send_reset_password_email("someone@example.com", "the-token")

        recipient, subject, html = send.call_args.args
        assert recipient == "someone@example.com"
        assert "reset" in subject.lower()
        assert "reset-password?token=the-token" in html

    def test_the_reset_link_is_built_from_the_configured_public_address(self):
        from app.utils import mailer

        with patch.object(
            mailer.settings, "server_host", "https://demo.example.com"
        ), patch.object(mailer, "send_email", return_value=True) as send:
            mailer.send_reset_password_email("someone@example.com", "the-token")

        _, _, html = send.call_args.args
        assert "https://demo.example.com/reset-password?token=the-token" in html
