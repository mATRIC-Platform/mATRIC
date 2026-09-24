"""Tests for the queue subscribers and the storage helpers.

Subscribers are long running consumers, so the part worth testing is their
message handling: what they do with a well formed message, and what they do
with a malformed one. A subscriber that raises on bad input stops consuming,
so the handling of malformed messages matters as much as the happy path.
"""

from unittest.mock import MagicMock, patch

import pytest


class TestAgentUpdateSubscriber:
    """Telemetry messages become points in the time series store."""

    @pytest.fixture
    def subscriber(self):
        from app.rabbitmq import subscriber_agent_update as module

        with patch.object(module, "RabbitMQConsumer"), patch.object(
            module, "InfluxDBWriter"
        ):
            instance = module.AgentUpdateSubscriber()
        instance.influx_writer = MagicMock()
        return instance

    def test_a_valid_message_is_written_to_storage(self, subscriber):
        subscriber.process_message(
            {"ap_id": "ap-001", "payload": {"throughput": 120.5}}
        )
        subscriber.influx_writer.write_data.assert_called_once()
        measurement, data = subscriber.influx_writer.write_data.call_args.args
        assert measurement == "agent/ap-001/data"
        assert data["throughput"] == 120.5

    def test_a_payload_supplied_as_text_is_deserialised(self, subscriber):
        subscriber.process_message({"ap_id": "ap-001", "payload": '{"throughput": 99}'})
        _, data = subscriber.influx_writer.write_data.call_args.args
        assert data["throughput"] == 99

    def test_a_message_without_an_identifier_is_ignored(self, subscriber):
        subscriber.process_message({"payload": {"throughput": 1}})
        subscriber.influx_writer.write_data.assert_not_called()

    def test_a_message_without_a_payload_is_ignored(self, subscriber):
        subscriber.process_message({"ap_id": "ap-001"})
        subscriber.influx_writer.write_data.assert_not_called()

    def test_a_storage_failure_does_not_stop_the_subscriber(self, subscriber):
        subscriber.influx_writer.write_data.side_effect = RuntimeError("influx down")
        # The consumer must survive, so no exception should escape.
        subscriber.process_message(
            {"ap_id": "ap-001", "payload": {"throughput": 120.5}}
        )

    def test_malformed_payload_text_does_not_stop_the_subscriber(self, subscriber):
        subscriber.process_message({"ap_id": "ap-001", "payload": "not json at all"})
        subscriber.influx_writer.write_data.assert_not_called()


class TestCommandSubscriber:
    """Commands are delivered to the access point's own endpoint."""

    @pytest.fixture
    def subscriber(self):
        from app.rabbitmq import subscriber_agent_command as module

        with patch.object(module, "RabbitMQConsumer"), patch.object(
            module, "SessionLocal"
        ):
            instance = module.CommandSubscriber()
        return instance

    def test_a_command_is_posted_to_the_agent_endpoint(self, subscriber):
        from app.rabbitmq import subscriber_agent_command as module

        with patch.object(
            subscriber,
            "get_agent_config",
            return_value={"api_url": "http://access-point.example/commands"},
        ), patch.object(module, "requests") as requests:
            requests.post.return_value = MagicMock(status_code=200)
            subscriber.process_message({"agent_id": "ap-001", "command": "turn_on"})

        url = requests.post.call_args.args[0]
        assert url == "http://access-point.example/commands/ap-001"
        assert requests.post.call_args.kwargs["json"] == {"command": "turn_on"}

    def test_a_message_without_a_command_is_refused(self, subscriber):
        assert subscriber.process_message({"agent_id": "ap-001"}) is False

    def test_a_message_without_an_agent_is_refused(self, subscriber):
        assert subscriber.process_message({"command": "turn_on"}) is False

    def test_an_agent_without_an_api_url_is_refused(self, subscriber):
        with patch.object(subscriber, "get_agent_config", return_value={}):
            assert (
                subscriber.process_message({"agent_id": "ap-001", "command": "turn_on"})
                is False
            )

    def test_an_unreachable_access_point_does_not_stop_the_subscriber(self, subscriber):
        from app.rabbitmq import subscriber_agent_command as module

        with patch.object(
            subscriber,
            "get_agent_config",
            return_value={"api_url": "http://access-point.example/commands"},
        ), patch.object(module, "requests") as requests:
            requests.post.side_effect = OSError("connection refused")
            # No exception should escape, or the consumer stops.
            subscriber.process_message({"agent_id": "ap-001", "command": "turn_on"})


class TestInfluxDBReaderValidation:
    """Query inputs are validated before a query is assembled from them.

    The Flux query is built from the agent identifier and the time range, so
    a crafted value could otherwise change what the query does. Values that do
    not match the safe patterns are refused before any query is built.
    """

    @pytest.fixture
    def reader(self):
        from app.utils import influxdb_reader as module

        with patch.object(module, "InfluxDBClient"):
            return module.InfluxDBReader()

    def test_an_identifier_containing_a_quote_is_refused(self, reader):
        with pytest.raises(ValueError):
            reader.query_agent_data(
                'ap-001" or true', "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
            )

    def test_an_identifier_containing_a_space_is_refused(self, reader):
        with pytest.raises(ValueError):
            reader.query_agent_data(
                "ap 001", "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
            )

    def test_an_identifier_containing_a_slash_is_refused(self, reader):
        """A slash would let a caller reach into a different measurement."""
        with pytest.raises(ValueError):
            reader.query_agent_data(
                'ap-001/data")|>drop(', "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
            )

    def test_a_time_containing_a_query_fragment_is_refused(self, reader):
        with pytest.raises(ValueError):
            reader.query_agent_data(
                "ap-001", "2026-01-01T00:00:00Z) |> drop()", "2026-01-02T00:00:00Z"
            )

    def test_nothing_is_queried_when_validation_fails(self, reader):
        with pytest.raises(ValueError):
            reader.query_agent_data(
                "bad id", "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
            )
        reader.client.query_api.assert_not_called()

    def test_an_ordinary_identifier_and_range_pass_validation(self, reader):
        reader.client.query_api.return_value.query.return_value = []
        assert (
            reader.query_agent_data(
                "ap-001", "2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"
            )
            == []
        )

    def test_a_relative_duration_passes_validation(self, reader):
        """Flux accepts durations such as -5m as well as timestamps."""
        reader.client.query_api.return_value.query.return_value = []
        assert reader.query_agent_data("ap-001", "-5m", "-1m") == []

    def test_a_function_call_in_a_time_value_is_refused(self, reader):
        """Every caller passes RFC3339 timestamps, so a call such as now() is never legitimate."""
        with pytest.raises(ValueError):
            reader.query_agent_data("ap-001", "-5m", "now()")
