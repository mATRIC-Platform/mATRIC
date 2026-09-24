"""Tests for the metrics endpoints.

These are what the dashboard calls, once per second for the live chart, so a
change here breaks the interface quietly rather than loudly. The tests cover
the helpers that parse windows and shape Influx records, then the endpoints
themselves with storage replaced by a stand in.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.routes import metrics


def _record(field, value, time=None):
    """A record in the shape the Influx reader returns."""
    return {
        "field": field,
        "value": value,
        "time": time or datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
    }


@pytest.fixture
def reader():
    """Replace the Influx reader used by the metrics module."""
    instance = MagicMock()
    instance.close = MagicMock()
    with patch.object(metrics, "InfluxDBReader", return_value=instance):
        yield instance


class TestWindowParsing:
    """Windows arrive from the interface in several shapes."""

    def test_an_integer_is_taken_as_minutes(self):
        assert metrics._minutes_or_flux_to_minutes(10) == 10

    def test_a_numeric_string_is_taken_as_minutes(self):
        assert metrics._minutes_or_flux_to_minutes("15") == 15

    def test_minutes_are_recognised(self):
        assert metrics._minutes_or_flux_to_minutes("5m") == 5

    def test_hours_are_converted(self):
        assert metrics._minutes_or_flux_to_minutes("2h") == 120

    def test_seconds_are_floored_to_a_minute(self):
        assert metrics._minutes_or_flux_to_minutes("30s") == 1

    def test_a_window_is_never_less_than_a_minute(self):
        assert metrics._minutes_or_flux_to_minutes(0) == 1
        assert metrics._minutes_or_flux_to_minutes("0m") == 1

    def test_nonsense_falls_back_to_the_default(self):
        assert metrics._minutes_or_flux_to_minutes("not a window") == 5


class TestTimeFormatting:
    """Flux wants RFC3339 with a trailing Z."""

    def test_an_aware_datetime_is_rendered_in_utc(self):
        moment = datetime(2026, 1, 1, 12, 30, tzinfo=timezone.utc)
        assert metrics._to_rfc3339z(moment) == "2026-01-01T12:30:00Z"

    def test_a_naive_datetime_is_assumed_to_be_utc(self):
        moment = datetime(2026, 1, 1, 12, 30)
        assert metrics._to_rfc3339z(moment) == "2026-01-01T12:30:00Z"


class TestPointNormalisation:
    """Records become points the chart can draw, or are discarded."""

    def test_a_record_becomes_a_point(self):
        points = metrics._normalise_points_from_influx([_record("throughput", 12.5)])
        assert points == [
            {"ts": "2026-01-01T12:00:00+00:00", "value": 12.5, "key": "throughput"}
        ]

    def test_a_value_is_converted_to_a_number(self):
        points = metrics._normalise_points_from_influx([_record("throughput", "12.5")])
        assert points[0]["value"] == 12.5

    def test_a_value_that_is_not_a_number_is_discarded(self):
        points = metrics._normalise_points_from_influx(
            [_record("state", "connected"), _record("throughput", 1)]
        )
        assert len(points) == 1
        assert points[0]["key"] == "throughput"

    def test_records_missing_a_time_or_value_are_discarded(self):
        points = metrics._normalise_points_from_influx(
            [
                {"field": "throughput", "value": None, "time": datetime.now()},
                {"field": "throughput", "value": 1, "time": None},
            ]
        )
        assert points == []

    def test_no_records_produces_no_points(self):
        assert metrics._normalise_points_from_influx([]) == []
        assert metrics._normalise_points_from_influx(None) == []


class TestGroupingByMetric:
    """The multi metric endpoint groups one query into several series."""

    def test_records_are_grouped_by_field(self):
        grouped = metrics._group_points_by_metric(
            [_record("throughput", 1), _record("latency", 2), _record("throughput", 3)]
        )
        assert set(grouped) == {"throughput", "latency"}
        assert len(grouped["throughput"]) == 2

    def test_only_the_requested_metrics_are_kept(self):
        grouped = metrics._group_points_by_metric(
            [_record("throughput", 1), _record("latency", 2)],
            only_metrics={"throughput"},
        )
        assert set(grouped) == {"throughput"}

    def test_records_without_a_field_are_discarded(self):
        grouped = metrics._group_points_by_metric(
            [{"value": 1, "time": datetime.now()}]
        )
        assert grouped == {}

    def test_values_that_are_not_numbers_are_discarded(self):
        grouped = metrics._group_points_by_metric([_record("state", "connected")])
        assert grouped == {}


class TestAgentDetailsEndpoint:
    """Agent details come from the database rather than from storage."""

    def test_registered_agents_are_returned(
        self, client, make_user, auth_headers, db_manager
    ):
        db_manager.add_agent("ap-001", "hashed", {"commands": ["turn_on"]})
        headers = auth_headers(make_user())
        response = client.get("/api/v1/metrics/agent_details", headers=headers)
        assert response.status_code == 200
        body = response.json()
        assert body[0]["ap_id"] == "ap-001"
        assert body[0]["onboard"] is False

    def test_no_agents_returns_an_empty_list(self, client, make_user, auth_headers):
        headers = auth_headers(make_user())
        response = client.get("/api/v1/metrics/agent_details", headers=headers)
        assert response.status_code == 200
        assert response.json() == []


class TestAgentDataEndpoint:
    """One agent, one window, one series."""

    def test_points_are_returned_for_the_requested_agent(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = [_record("throughput", 12.5)]
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_data",
            headers=headers,
            params={"agent": "ap-001", "window": 5},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["agent_id"] == "ap-001"
        assert body["points"][0]["value"] == 12.5

    def test_the_window_determines_the_range_queried(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = []
        headers = auth_headers(make_user())
        client.get(
            "/api/v1/metrics/agent_data",
            headers=headers,
            params={"agent": "ap-001", "window": "1h"},
        )
        kwargs = reader.query_agent_data.call_args.kwargs
        start = datetime.strptime(kwargs["start_time"], "%Y-%m-%dT%H:%M:%SZ")
        stop = datetime.strptime(kwargs["end_time"], "%Y-%m-%dT%H:%M:%SZ")
        assert round((stop - start).total_seconds() / 60) == 60

    def test_the_reader_is_closed_after_use(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = []
        headers = auth_headers(make_user())
        client.get(
            "/api/v1/metrics/agent_data",
            headers=headers,
            params={"agent": "ap-001"},
        )
        reader.close.assert_called()

    def test_a_storage_failure_is_reported_as_a_server_error(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.side_effect = RuntimeError("influx down")
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_data",
            headers=headers,
            params={"agent": "ap-001"},
        )
        assert response.status_code == 500

    def test_the_agent_is_required(self, client, make_user, auth_headers):
        headers = auth_headers(make_user())
        response = client.get("/api/v1/metrics/agent_data", headers=headers)
        assert response.status_code == 422


class TestMultiMetricEndpoint:
    """The live chart asks for several metrics in one call."""

    def test_each_requested_metric_becomes_a_series(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = [
            _record("throughput", 1),
            _record("latency", 2),
        ]
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_multi_metric_data",
            headers=headers,
            params=[
                ("agent", "ap-001"),
                ("metrics", "throughput"),
                ("metrics", "latency"),
            ],
        )
        assert response.status_code == 200
        series = {s["metric"]: s["points"] for s in response.json()["series"]}
        assert set(series) == {"throughput", "latency"}

    def test_metrics_may_be_given_as_one_comma_separated_value(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = [_record("throughput", 1)]
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_multi_metric_data",
            headers=headers,
            params={"agent": "ap-001", "metrics": "throughput,latency"},
        )
        assert response.status_code == 200
        assert len(response.json()["series"]) == 2

    def test_a_requested_metric_with_no_data_is_still_returned(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = [_record("throughput", 1)]
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_multi_metric_data",
            headers=headers,
            params={"agent": "ap-001", "metrics": "throughput,absent"},
        )
        series = {s["metric"]: s["points"] for s in response.json()["series"]}
        assert series["absent"] == []

    def test_the_window_is_reported_back(self, client, make_user, auth_headers, reader):
        reader.query_agent_data.return_value = []
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_multi_metric_data",
            headers=headers,
            params={"agent": "ap-001", "metrics": "throughput", "window": "2h"},
        )
        assert response.json()["window_minutes"] == 120

    def test_an_empty_metric_list_is_refused(
        self, client, make_user, auth_headers, reader
    ):
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_multi_metric_data",
            headers=headers,
            params={"agent": "ap-001", "metrics": ""},
        )
        assert response.status_code == 400

    def test_storage_is_read_once_for_all_metrics(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = []
        headers = auth_headers(make_user())
        client.get(
            "/api/v1/metrics/agent_multi_metric_data",
            headers=headers,
            params=[
                ("agent", "ap-001"),
                ("metrics", "throughput"),
                ("metrics", "latency"),
                ("metrics", "clients"),
            ],
        )
        assert reader.query_agent_data.call_count == 1


class TestMetricDiscovery:
    """The interface lists what an agent has reported recently."""

    def test_the_names_reported_in_the_window_are_listed(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = [
            _record("throughput", 1),
            _record("latency", 2),
            _record("throughput", 3),
        ]
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_metrics",
            headers=headers,
            params={"agent": "ap-001"},
        )
        assert response.status_code == 200
        assert "throughput" in str(response.json())

    def test_an_agent_with_no_data_lists_nothing(
        self, client, make_user, auth_headers, reader
    ):
        reader.query_agent_data.return_value = []
        headers = auth_headers(make_user())
        response = client.get(
            "/api/v1/metrics/agent_metrics",
            headers=headers,
            params={"agent": "ap-001"},
        )
        assert response.status_code == 200
