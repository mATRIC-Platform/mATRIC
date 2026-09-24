from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import TokenData, get_current_user

# Project imports
from app.dependencies import get_db
from app.models import Agents  # SQLAlchemy Agents model
from app.utils.influxdb_reader import InfluxDBReader

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------- Helper functions ----------------


def _minutes_or_flux_to_minutes(window: str | int) -> int:
    """
    Convert common window inputs to minutes:
    - int -> minutes
    - '5m' -> 5
    - '1h' -> 60
    - '30s' -> 1 (floored to 1 minute)
    """
    if isinstance(window, int):
        return max(1, window)
    s = str(window).strip().lower()
    try:
        if s.endswith("m"):
            return max(1, int(s[:-1] or "1"))
        if s.endswith("h"):
            return max(1, int(s[:-1] or "1") * 60)
        if s.endswith("s"):
            return 1
        return max(1, int(s))
    except Exception:
        return 5


def _to_rfc3339z(dt: datetime) -> str:
    """
    Convert a timezone aware datetime to RFC3339 with 'Z' (Flux friendly).
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalise_points_from_influx(records: Iterable[dict[str, Any]]) -> list[dict]:
    """
    Keep the original 'field' from Influx, plus timestamp and value.
    Output shape per point:
      { "ts": "<ISO>", "value": <float>, "key": "<field name>" }
    """
    pts: list[dict] = []
    for rec in records or []:
        t = rec.get("time")
        v = rec.get("value")
        k = rec.get("field")  # this is the key name from payload
        if t is None or v is None:
            continue
        ts = t.isoformat() if hasattr(t, "isoformat") else str(t)
        try:
            val = float(v)
        except (TypeError, ValueError):
            continue
        pts.append({"ts": ts, "value": val, "key": k})
    return pts


def _get_agent_data_via_reader(
    ap_id: str, start: datetime, stop: datetime
) -> list[dict]:
    """
    InfluxDBReader.query_agent_data(agent_id: str, start_time: str, end_time: str)
    Times are sent as RFC3339 with 'Z'.
    """
    reader = InfluxDBReader()
    try:
        data = reader.query_agent_data(
            agent_id=ap_id,
            start_time=_to_rfc3339z(start),
            end_time=_to_rfc3339z(stop),
        )
        return _normalise_points_from_influx(data)
    finally:
        try:
            reader.close()
        except Exception:
            pass


# ---------------- Endpoints ----------------


@router.get("/agent_details")
def agent_details(
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    """
    Return agents directly from the database with these fields:
    id, ap_id, configuration, onboard.

    """
    try:
        rows: list[Agents] = db.query(Agents).all()
        return [
            {
                "id": str(row.id),
                "ap_id": row.ap_id,
                "configuration": row.configuration or {},
                "onboard": bool(row.onboard),
            }
            for row in rows
        ]
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Metrics query failed")
        raise HTTPException(status_code=500, detail="The metrics query failed") from e


@router.get("/agent_data")
def get_agent_data(
    agent: str = Query(
        ...,
        description="Agent ap_id (exact value used in Influx measurement 'agent/<ap_id>/data')",
    ),
    window: str | int = Query(
        5, description="Window size, for example 1, 5, 10 (minutes) or '1h'"
    ),
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    """
    Pull time series for one agent using your exact InfluxDB reader (JWT required).
    Works only with the agent's ap_id. Returns the key from Influx as 'key'.
    """
    try:
        win_min = _minutes_or_flux_to_minutes(window)
        stop = datetime.now(timezone.utc)
        start = stop - timedelta(minutes=win_min)

        points = _get_agent_data_via_reader(ap_id=agent, start=start, stop=stop)
        return {"agent_id": agent, "points": points}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Metrics query failed")
        raise HTTPException(status_code=500, detail="The metrics query failed") from e


# ---------------- New helpers for multi metric endpoint ----------------


def _get_raw_agent_data_window(
    ap_id: str, start: datetime, stop: datetime
) -> list[dict[str, Any]]:
    """
    Return raw records from Influx for an agent over a time window.
    This is used to derive multi metric series without changing existing logic.
    """
    reader = InfluxDBReader()
    try:
        data = reader.query_agent_data(
            agent_id=ap_id,
            start_time=_to_rfc3339z(start),
            end_time=_to_rfc3339z(stop),
        )
        return list(data or [])
    finally:
        try:
            reader.close()
        except Exception:
            pass


def _group_points_by_metric(
    raw_records: Iterable[dict[str, Any]],
    only_metrics: set[str] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """
    Group raw Influx records by metric (field), normalising to:
      { "ts": "<ISO>", "value": <float> }
    'only_metrics' can be used to restrict which fields we keep.
    """
    series: dict[str, list[dict[str, Any]]] = {}

    # Normalise metric names to strings for comparison
    filter_set: set[str] | None = None
    if only_metrics is not None:
        filter_set = {str(m) for m in only_metrics}

    for rec in raw_records or []:
        field = rec.get("field")
        if not field:
            continue
        metric_name = str(field)

        if filter_set is not None and metric_name not in filter_set:
            continue

        t = rec.get("time")
        v = rec.get("value")
        if t is None or v is None:
            continue

        ts = t.isoformat() if hasattr(t, "isoformat") else str(t)
        try:
            val = float(v)
        except (TypeError, ValueError):
            continue

        series.setdefault(metric_name, []).append({"ts": ts, "value": val})

    return series


# ---------------- New multi metric endpoint ----------------


@router.get("/agent_multi_metric_data")
def get_agent_multi_metric_data(
    agent: str = Query(
        ...,
        description="Agent ap_id (same value used in Influx measurement 'agent/<ap_id>/data')",
    ),
    metrics: list[str] = Query(
        ...,
        description=(
            "Metric names (Influx 'field' values). "
            "Can be repeated, e.g. metrics=throughput&metrics=latency, "
            "or a single comma separated string."
        ),
    ),
    window: str | int = Query(
        5,
        description="Window size, for example 1, 5, 10 (minutes) or '1h'",
    ),
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    """
    Return time series for **multiple metrics** for a given agent over the same time window.

    This is the endpoint the real time chart will call once per second.
    The frontend can select many metrics; we fetch them in a single Influx query and
    group by metric (field) server-side.

    Response shape:
    {
      "agent_id": "<ap_id>",
      "window_minutes": <int>,
      "series": [
        { "metric": "throughput", "points": [ { "ts": "...", "value": 123.4 }, ... ] },
        { "metric": "latency",    "points": [ ... ] },
        ...
      ]
    }
    """
    try:
        # Normalise window
        win_min = _minutes_or_flux_to_minutes(window)
        stop = datetime.now(timezone.utc)
        start = stop - timedelta(minutes=win_min)

        # Normalise metrics: support both repeated & comma separated usage
        requested: list[str] = []
        for m in metrics or []:
            if not m:
                continue
            # split comma separated in case someone sends "m1,m2"
            parts = [p.strip() for p in str(m).split(",") if p.strip()]
            requested.extend(parts)

        if not requested:
            raise HTTPException(
                status_code=400, detail="At least one metric must be specified"
            )

        metric_set = set(requested)

        # Single Influx read, group by metric
        raw = _get_raw_agent_data_window(ap_id=agent, start=start, stop=stop)
        grouped = _group_points_by_metric(raw_records=raw, only_metrics=metric_set)

        # Ensure every requested metric is present in output (possibly empty)
        series: list[dict[str, Any]] = []
        for name in sorted(metric_set):
            points = grouped.get(name, [])
            series.append(
                {
                    "metric": name,
                    "points": points,
                }
            )

        return {
            "agent_id": agent,
            "window_minutes": win_min,
            "series": series,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Metrics query failed")
        raise HTTPException(status_code=500, detail="The metrics query failed") from e


# ----- Helpers & endpoint to list metric names for an agent -----


def _get_agent_metric_names(ap_id: str, start: datetime, stop: datetime) -> list[str]:
    """
    Derive the list of unique metric names (Influx 'field' values) for a given agent
    within the specified time window.
    """
    # Reuse the same raw window helper used by the multi metric endpoint
    raw_records = _get_raw_agent_data_window(ap_id=ap_id, start=start, stop=stop)
    names: set[str] = set()
    for rec in raw_records:
        field = rec.get("field")
        if field:
            names.add(str(field))
    return sorted(names)


@router.get("/agent_metrics")
def list_agent_metrics(
    agent: str = Query(
        ...,
        description="Agent ap_id (same value used in Influx measurement 'agent/<ap_id>/data')",
    ),
    window: str | int = Query(
        5,
        description="Window size for discovering metrics, e.g. 1, 5, 10 (minutes) or '1h'",
    ),
    db: Session = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    """
    Return the list of metric names (Influx 'field' values) available for this agent
    in the given time window. Used by the frontend to populate the checkbox list.

    Response:
    {
      "agent_id": "<ap_id>",
      "window_minutes": <int>,
      "metrics": [
        { "name": "aa", "label": "aa" },
        { "name": "bb", "label": "bb" },
        ...
      ]
    }
    """
    try:
        win_min = _minutes_or_flux_to_minutes(window)
        stop = datetime.now(timezone.utc)
        start = stop - timedelta(minutes=win_min)

        names = _get_agent_metric_names(ap_id=agent, start=start, stop=stop)
        return {
            "agent_id": agent,
            "window_minutes": win_min,
            "metrics": [{"name": n, "label": n} for n in names],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail="The metrics query failed",
        ) from e
