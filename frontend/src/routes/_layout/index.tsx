// frontend/src/routes/_layout/index.tsx
import { useEffect, useMemo, useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { createFileRoute } from "@tanstack/react-router";
import { API_BASE, getToken } from "../../lib/auth";

type AgentRow = {
  id: string;
  ap_id: string;
  configuration: Record<string, unknown>;
  onboard: boolean;
};

type AgentPoint = { ts: string; value: number; key?: string | null };
type AgentSeries = { agent_id: string; points: AgentPoint[] };

// Multi metric backend response
type MultiMetricSeries = {
  agent_id: string;
  window_minutes: number;
  series: {
    metric: string;
    points: { ts: string; value: number }[];
  }[];
};

// Metric list response
type AgentMetricsListResponse = {
  agent_id: string;
  window_minutes: number;
  metrics: { name: string; label: string }[];
};

async function apiGet<T>(path: string): Promise<T> {
  const token = getToken();
  if (!token) throw new Error("No token found. Please sign in.");
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
    credentials: "include",
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${path} failed: ${res.status} ${text}`);
  }
  return res.json();
}

async function getAgentDetails(): Promise<AgentRow[]> {
  return apiGet<AgentRow[]>("/metrics/agent_details");
}

// Multi metric data for chart
async function getAgentMultiMetricData(
  agentApId: string,
  metrics: string[],
  windowMinutes: number
): Promise<MultiMetricSeries> {
  const u = new URL(`${API_BASE}/metrics/agent_multi_metric_data`);
  u.searchParams.set("agent", agentApId);
  u.searchParams.set("window", String(windowMinutes));

  if (metrics.length > 0) {
    u.searchParams.set("metrics", metrics.join(","));
  }

  const token = getToken();
  if (!token) throw new Error("No token found. Please sign in.");
  const res = await fetch(u.toString(), {
    headers: { Authorization: `Bearer ${token}` },
    credentials: "include",
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`agent_multi_metric_data failed: ${res.status} ${text}`);
  }
  return res.json();
}

// Real metric names list
async function getAgentMetricNames(
  agentApId: string,
  windowMinutes: number
): Promise<string[]> {
  const path = `/metrics/agent_metrics?agent=${encodeURIComponent(
    agentApId
  )}&window=${windowMinutes}`;
  const resp = await apiGet<AgentMetricsListResponse>(path);
  return resp.metrics.map((m) => m.name);
}

// Convert multi metric response into the flat structure used by prepareChart
function multiToAgentSeries(m: MultiMetricSeries): AgentSeries {
  const points: AgentPoint[] = [];
  for (const s of m.series) {
    for (const p of s.points) {
      points.push({
        ts: p.ts,
        value: p.value,
        key: s.metric,
      });
    }
  }
  return { agent_id: m.agent_id, points };
}

function prepareChart(series: AgentSeries | null) {
  if (!series || series.points.length === 0)
    return { rows: [] as any[], keys: [] as string[] };

  const byKey: Record<string, AgentPoint[]> = {};
  for (const p of series.points) (byKey[p.key ?? "value"] ||= []).push(p);

  const allTs = Array.from(new Set(series.points.map((p) => p.ts))).sort();
  const rows = allTs.map((ts) => {
    const row: any = { ts, t: new Date(ts).getTime() };
    for (const [k, arr] of Object.entries(byKey)) {
      const f = arr.find((p) => p.ts === ts);
      row[k] = typeof f?.value === "number" ? f.value : null;
    }
    return row;
  });
  return { rows, keys: Object.keys(byKey) };
}

function DashboardIndex(): JSX.Element {
  const [agents, setAgents] = useState<AgentRow[]>([]);
  const [agent, setAgent] = useState<string>("");

  // Fixed time window (minutes)
  const [windowMins] = useState<number>(5);

  const [series, setSeries] = useState<AgentSeries | null>(null);
  const [loadingAgents, setLoadingAgents] = useState<boolean>(true);
  const [loadingSeries, setLoadingSeries] = useState<boolean>(false);
  const [err, setErr] = useState<string | null>(null);

  // Metric selector state
  const [allMetrics, setAllMetrics] = useState<string[]>([]);
  const [selectedMetrics, setSelectedMetrics] = useState<string[]>([]);
  const [filter, setFilter] = useState<string>("");
  const [loadingMetrics, setLoadingMetrics] = useState<boolean>(false);

  // Live / auto-refresh state
  const [isLive, setIsLive] = useState<boolean>(true);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  // Load agents
  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const rows = await getAgentDetails();
        if (!mounted) return;
        setAgents(rows);
        if (!agent && rows.length > 0) {
          const first = rows.find((r) => r.onboard) ?? rows[0];
          setAgent(first.ap_id);
        }
      } catch (e: any) {
        setErr(e?.message ?? "Failed to load agents");
      } finally {
        setLoadingAgents(false);
      }
    })();
    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load metric names when agent / window changes
  useEffect(() => {
    if (!agent) return;
    let mounted = true;

    setLoadingMetrics(true);
    (async () => {
      try {
        const names = await getAgentMetricNames(agent, windowMins);
        if (!mounted) return;

        setAllMetrics(names);

        // Keep intersection of previously selected metrics,
        // or default to "all" if nothing remains selected.
        setSelectedMetrics((prev) => {
          const validPrev = prev.filter((m) => names.includes(m));
          if (validPrev.length > 0) return validPrev;
          return names; // default: select all metrics for this agent
        });
      } catch (e: any) {
        if (!mounted) return;
        setErr(e?.message ?? "Failed to load metrics");
        setAllMetrics([]);
        setSelectedMetrics([]);
      } finally {
        if (mounted) setLoadingMetrics(false);
      }
    })();

    return () => {
      mounted = false;
    };
  }, [agent, windowMins]);

  // Initial / dependency-based fetch with spinner
  useEffect(() => {
    if (!agent) return;
    if (selectedMetrics.length === 0) {
      setSeries(null);
      return;
    }

    let mounted = true;
    setLoadingSeries(true);
    setErr(null);

    (async () => {
      try {
        const resp = await getAgentMultiMetricData(
          agent,
          selectedMetrics,
          windowMins
        );
        if (!mounted) return;
        const s = multiToAgentSeries(resp);
        setSeries(s);
        setLastUpdated(new Date());
      } catch (e: any) {
        if (!mounted) return;
        setErr(e?.message ?? "Failed to load series");
        setSeries(null);
      } finally {
        if (mounted) setLoadingSeries(false);
      }
    })();

    return () => {
      mounted = false;
    };
  }, [agent, windowMins, selectedMetrics]);

  // Auto refresh every 1 second when live
  useEffect(() => {
    if (!isLive) return;
    if (!agent) return;
    if (selectedMetrics.length === 0) return;

    let cancelled = false;

    const tick = async () => {
      try {
        const resp = await getAgentMultiMetricData(
          agent,
          selectedMetrics,
          windowMins
        );
        if (cancelled) return;
        const s = multiToAgentSeries(resp);
        setSeries(s);
        setLastUpdated(new Date());
      } catch {
        // ignore errors in the background poll to avoid spamming the UI
      }
    };

    const id = window.setInterval(tick, 1000);

    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [agent, windowMins, selectedMetrics, isLive]);

  const prepared = useMemo(() => prepareChart(series), [series]);
  const tokenMissing = !getToken();

  const CHART_HEIGHT = 520;

  // Metric selector helpers
  const filteredMetrics = allMetrics.filter((m) =>
    m.toLowerCase().includes(filter.toLowerCase())
  );

  const toggleMetric = (metric: string) => {
    setSelectedMetrics((prev) =>
      prev.includes(metric) ? prev.filter((m) => m !== metric) : [...prev, metric]
    );
  };

  const selectAll = () => setSelectedMetrics([...allMetrics]);
  const deselectAll = () => setSelectedMetrics([]);

  return (
    <div style={{ display: "grid", gap: 16, padding: 16 }}>
      <h2 style={{ margin: 0 }}>Metrics</h2>

      {tokenMissing && (
        <div style={{ color: "crimson" }}>
          You’re not signed in. Go to <b>User Settings</b> (or your login page) and
          sign in, or set the token via your existing flow.
        </div>
      )}

      <div
        style={{
          display: "flex",
          gap: 12,
          alignItems: "center",
          flexWrap: "wrap",
        }}
      >
        <div>
          <label
            style={{ display: "block", fontSize: 12, opacity: 0.8 }}
          >
            Agent (ap_id)
          </label>
          {loadingAgents ? (
            <div>Loading agents…</div>
          ) : (
            <select
              value={agent}
              onChange={(e) => setAgent(e.target.value)}
              style={{ padding: 8, borderRadius: 8, minWidth: 220 }}
            >
              {agents.map((a) => (
                <option key={a.id} value={a.ap_id}>
                  {a.ap_id}
                  {a.onboard ? "" : " (not onboarded)"}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Metric selector panel */}
      <div
        style={{
          border: "1px solid #ddd",
          borderRadius: 8,
          padding: 12,
          maxWidth: 600,
          background: "#fafafa",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 8,
          }}
        >
          <input
            type="text"
            placeholder="Search metrics..."
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            style={{
              flex: 1,
              padding: 6,
              borderRadius: 6,
              border: "1px solid #ccc",
              marginRight: 8,
            }}
          />
          <button onClick={selectAll} style={{ marginRight: 4 }}>
            Select all
          </button>
          <button onClick={deselectAll}>Deselect all</button>
        </div>
        <div
          style={{
            maxHeight: 160,
            overflowY: "auto",
            border: "1px solid #eee",
            borderRadius: 6,
            padding: 6,
            background: "#fff",
          }}
        >
          {loadingMetrics ? (
            <div style={{ color: "#888" }}>Loading metrics…</div>
          ) : filteredMetrics.length === 0 ? (
            <div style={{ color: "#888" }}>No metrics match your search.</div>
          ) : (
            filteredMetrics.map((m) => (
              <label
                key={m}
                style={{ display: "block", padding: "2px 4px" }}
              >
                <input
                  type="checkbox"
                  checked={selectedMetrics.includes(m)}
                  onChange={() => toggleMetric(m)}
                  style={{ marginRight: 6 }}
                />
                {m}
              </label>
            ))
          )}
        </div>
      </div>

      {/* Live controls */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 12,
          fontSize: 13,
        }}
      >
        <button
          onClick={() => setIsLive((v) => !v)}
          style={{ padding: "6px 12px", borderRadius: 6 }}
        >
          {isLive ? "Pause live" : "Resume live"}
        </button>
        {lastUpdated && (
          <span style={{ opacity: 0.7 }}>
            Last updated: {lastUpdated.toLocaleTimeString()}
          </span>
        )}
      </div>

      {err && <div style={{ color: "crimson" }}>{err}</div>}

      <div
        style={{
          width: "100%",
          height: CHART_HEIGHT,
          border: "1px solid #eee",
          borderRadius: 12,
          padding: 8,
        }}
      >
        {loadingSeries ? (
          <div style={{ padding: 12 }}>Loading chart…</div>
        ) : prepared.rows.length === 0 ? (
          <div style={{ padding: 12 }}>No data in this window.</div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart
              data={prepared.rows}
              margin={{ top: 10, right: 20, left: 0, bottom: 10 }}
            >
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis
                dataKey="t"
                type="number"
                domain={["auto", "auto"]}
                tickFormatter={(t: number) =>
                  new Date(t).toLocaleTimeString()
                }
              />
              <YAxis />
              <Tooltip
                labelFormatter={(t: number | string) =>
                  new Date(Number(t)).toLocaleString()
                }
              />
              <Legend />
              {prepared.keys.map((k) => (
                <Line
                  key={k}
                  type="monotone"
                  dataKey={k}
                  dot={false}
                  strokeWidth={2}
                  isAnimationActive={false}
                  connectNulls
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}

// Index route under the root layout (no "/_layout/" in the key)
export const Route = createFileRoute("/")({
  component: DashboardIndex,
});
