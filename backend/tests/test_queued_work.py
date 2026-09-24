"""Tests for the remaining subscribers, the callback helper and the emulator.

These cover the second half of the queued work: the subscribers that answer a
request by querying storage and posting the result back through a callback,
the helper that performs that post, and the emulator's location handling.
"""

from unittest.mock import MagicMock, patch

import pytest


class TestHttpCallback:
    """Results travel back to the API as an HTTP post carrying the job number."""

    def test_the_job_number_is_carried_in_the_query_string(self):
        from app.utils import http_callback

        with patch.object(http_callback, "requests") as requests:
            requests.post.return_value = MagicMock(
                json=MagicMock(return_value={"status": "success"})
            )
            http_callback.send_callback(
                "job-1", "http://backend/api/v1/callback/agent_data", [{"value": 1}]
            )

        url = requests.post.call_args.args[0]
        assert url.endswith("?job_number=job-1")

    def test_the_data_is_sent_as_json(self):
        from app.utils import http_callback

        with patch.object(http_callback, "requests") as requests:
            requests.post.return_value = MagicMock(
                json=MagicMock(return_value={"status": "success"})
            )
            http_callback.send_callback(
                "job-1", "http://backend/api/v1/callback/agent_data", [{"value": 1}]
            )

        assert requests.post.call_args.kwargs["json"] == [{"value": 1}]

    def test_a_failed_callback_returns_nothing_rather_than_raising(self):
        import requests as real_requests

        from app.utils import http_callback

        with patch.object(http_callback, "requests") as requests:
            requests.exceptions = real_requests.exceptions
            requests.post.side_effect = real_requests.exceptions.ConnectionError(
                "backend unreachable"
            )
            result = http_callback.send_callback(
                "job-1", "http://backend/api/v1/callback/agent_data", [{"value": 1}]
            )

        assert result is None


class TestAgentDetailsSubscriber:
    """Details are gathered from the database and returned through a callback."""

    @pytest.fixture
    def subscriber(self):
        from app.rabbitmq import subscriber_agent_details as module

        with patch.object(module, "RabbitMQConsumer"), patch.object(
            module, "SessionLocal", create=True
        ):
            instance = module.AgentDetailsSubscriber()
        return instance

    def test_a_supported_task_gathers_details_and_calls_back(self, subscriber):
        from app.rabbitmq import subscriber_agent_details as module

        with patch.object(
            subscriber, "fetch_agent_details", return_value=[{"ap_id": "ap-001"}]
        ), patch.object(
            module, "send_callback", return_value={"status": "ok"}
        ) as callback:
            subscriber.process_message(
                {"job_number": "job-1", "task_type": "all_agents_details"}
            )

        job_number, url, details = callback.call_args.args
        assert job_number == "job-1"
        assert url.endswith("/callback/agent_details")
        assert details == [{"ap_id": "ap-001"}]

    def test_an_unsupported_task_type_is_ignored(self, subscriber):
        from app.rabbitmq import subscriber_agent_details as module

        with patch.object(subscriber, "fetch_agent_details") as fetch, patch.object(
            module, "send_callback"
        ) as callback:
            subscriber.process_message(
                {"job_number": "job-1", "task_type": "something_else"}
            )

        fetch.assert_not_called()
        callback.assert_not_called()

    def test_a_failed_callback_does_not_stop_the_subscriber(self, subscriber):
        from app.rabbitmq import subscriber_agent_details as module

        with patch.object(
            subscriber, "fetch_agent_details", return_value=[{"ap_id": "ap-001"}]
        ), patch.object(module, "send_callback", return_value=None):
            # A callback that fails is logged, and the consumer carries on.
            subscriber.process_message(
                {"job_number": "job-1", "task_type": "all_agents_details"}
            )

    def test_a_database_failure_does_not_stop_the_subscriber(self, subscriber):
        with patch.object(
            subscriber, "fetch_agent_details", side_effect=RuntimeError("db down")
        ):
            subscriber.process_message(
                {"job_number": "job-1", "task_type": "all_agents_details"}
            )


class TestAgentDataSubscriber:
    """Historical data is read from storage and returned through a callback."""

    @pytest.fixture
    def subscriber(self):
        from app.rabbitmq import subscriber_agent_data as module

        with patch.object(module, "RabbitMQConsumer"), patch.object(
            module, "InfluxDBReader"
        ):
            instance = module.SubscriberAgentData()
        instance.influxdb_reader = MagicMock()
        return instance

    def test_the_requested_agent_and_window_are_queried(self, subscriber):
        from app.rabbitmq import subscriber_agent_data as module

        subscriber.influxdb_reader.query_agent_data.return_value = []
        with patch.object(module, "send_callback", return_value={"status": "ok"}):
            subscriber.process_message(
                {
                    "job_number": "job-1",
                    "data": {
                        "agent_id": "ap-001",
                        "start_time": "2026-01-01T00:00:00Z",
                        "end_time": "2026-01-02T00:00:00Z",
                    },
                }
            )

        args = subscriber.influxdb_reader.query_agent_data.call_args.args
        assert args == ("ap-001", "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z")

    def test_the_result_is_returned_under_the_job_number(self, subscriber):
        from app.rabbitmq import subscriber_agent_data as module

        subscriber.influxdb_reader.query_agent_data.return_value = [
            {"value": 1, "field": "throughput"}
        ]
        with patch.object(
            module, "send_callback", return_value={"status": "ok"}
        ) as callback:
            subscriber.process_message(
                {
                    "job_number": "job-1",
                    "data": {
                        "agent_id": "ap-001",
                        "start_time": "2026-01-01T00:00:00Z",
                        "end_time": "2026-01-02T00:00:00Z",
                    },
                }
            )

        assert callback.call_args.args[0] == "job-1"

    def test_a_storage_failure_does_not_stop_the_subscriber(self, subscriber):
        subscriber.influxdb_reader.query_agent_data.side_effect = RuntimeError(
            "influx down"
        )
        subscriber.process_message(
            {
                "job_number": "job-1",
                "data": {
                    "agent_id": "ap-001",
                    "start_time": "2026-01-01T00:00:00Z",
                    "end_time": "2026-01-02T00:00:00Z",
                },
            }
        )


class TestEmulatorHelpers:
    """Locations may be given as coordinates or as a place name."""

    def test_a_coordinate_pair_is_parsed_without_a_lookup(self):
        from app.routes import emulator

        lat, lon, label = emulator.geocode_place("51.4545,-2.5879")
        assert lat == pytest.approx(51.4545)
        assert lon == pytest.approx(-2.5879)
        assert label == "51.45450,-2.58790"

    def test_a_place_name_without_a_token_is_refused(self):
        from fastapi import HTTPException

        from app.routes import emulator

        with patch.dict("os.environ", {}, clear=True):
            with pytest.raises(HTTPException) as raised:
                emulator.geocode_place("Bristol")
        assert raised.value.status_code == 400

    def test_a_place_name_is_looked_up_when_a_token_is_present(self):
        from app.routes import emulator

        response = MagicMock()
        response.json.return_value = {
            "features": [
                {"center": [-2.5879, 51.4545], "place_name": "Bristol, England"}
            ]
        }
        with patch.dict(
            "os.environ", {"MAPBOX_TOKEN": "token"}, clear=True
        ), patch.object(emulator.requests, "get", return_value=response):
            lat, lon, label = emulator.geocode_place("Bristol")

        assert lat == pytest.approx(51.4545)
        assert label == "Bristol, England"

    def test_a_location_that_cannot_be_found_is_refused(self):
        from fastapi import HTTPException

        from app.routes import emulator

        response = MagicMock()
        response.json.return_value = {"features": []}
        with patch.dict(
            "os.environ", {"MAPBOX_TOKEN": "token"}, clear=True
        ), patch.object(emulator.requests, "get", return_value=response):
            with pytest.raises(HTTPException) as raised:
                emulator.geocode_place("Nowhere at all")
        assert raised.value.status_code == 400

    def test_a_name_is_made_safe_for_use_as_an_identifier(self):
        from app.routes import emulator

        assert emulator._slugify_name("Bristol, England") == "Bristol-England"
        assert emulator._slugify_name("  spaces  everywhere  ") == "spaces-everywhere"
        assert emulator._slugify_name("!!!") == "Loc"

    def test_a_slug_is_bounded_in_length(self):
        from app.routes import emulator

        assert len(emulator._slugify_name("x" * 100)) <= 30

    def test_short_identifiers_are_distinct(self):
        from app.routes import emulator

        identifiers = {emulator._short_id() for _ in range(50)}
        assert len(identifiers) > 40
