/**
 * Tests for the dashboard.
 *
 * The dashboard is the screen users spend their time on. It lists the agents
 * the platform knows about, discovers which metrics each one has reported,
 * and draws the ones chosen. The tests replace the network and the chart
 * library, so what is under test is the page's own behaviour: what it asks
 * for, what it does with the answers, and what it shows when there are none.
 */
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

vi.mock("@tanstack/react-router", () => ({
  createFileRoute: () => (options: unknown) => options,
  Link: ({
    children,
    to,
    ...rest
  }: { children: React.ReactNode; to?: string }) => (
    <a href={to} {...rest}>
      {children}
    </a>
  ),
  useNavigate: () => vi.fn(),
}))

// Recharts measures its container, which jsdom cannot do, so the chart is
// replaced with a marker that records the series it was given.
vi.mock("recharts", () => {
  const Passthrough = ({ children }: { children?: React.ReactNode }) => (
    <div>{children}</div>
  )
  return {
    ResponsiveContainer: Passthrough,
    LineChart: Passthrough,
    Line: ({ dataKey }: { dataKey: string }) => (
      <div data-testid="series" data-key={dataKey} />
    ),
    XAxis: () => null,
    YAxis: () => null,
    CartesianGrid: () => null,
    Tooltip: () => null,
    Legend: () => null,
  }
})

import { Route } from "../src/routes/_layout/index"
import { renderPage } from "./support/render"

const Dashboard = (Route as unknown as { component: () => JSX.Element })
  .component

const agents = [
  { id: "1", ap_id: "ap-001", configuration: {}, onboard: true },
  { id: "2", ap_id: "ap-002", configuration: {}, onboard: true },
]

const metricNames = {
  metrics: [
    { name: "throughput", label: "Throughput" },
    { name: "latency", label: "Latency" },
  ],
}

const multiMetric = {
  agent_id: "ap-001",
  window_minutes: 5,
  series: [
    {
      metric: "throughput",
      points: [{ ts: "2026-01-01T12:00:00Z", value: 12.5 }],
    },
  ],
}

const respondWith = (body: unknown, ok = true) => ({
  ok,
  status: ok ? 200 : 500,
  json: async () => body,
  text: async () => JSON.stringify(body),
})

describe("the dashboard", () => {
  beforeEach(() => {
    localStorage.setItem("jwt", "a-token")
    global.fetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url.includes("agent_details")) return respondWith(agents)
      if (url.includes("agent_metrics")) return respondWith(metricNames)
      if (url.includes("agent_multi_metric_data"))
        return respondWith(multiMetric)
      return respondWith({})
    }) as unknown as typeof fetch
  })

  it("lists the agents the platform knows about", async () => {
    renderPage(<Dashboard />)
    expect(await screen.findByText(/ap-001/)).toBeInTheDocument()
  })

  it("asks the platform for the agents when it opens", async () => {
    renderPage(<Dashboard />)
    await waitFor(() =>
      expect(
        (global.fetch as ReturnType<typeof vi.fn>).mock.calls.some(([url]) =>
          String(url).includes("agent_details"),
        ),
      ).toBe(true),
    )
  })

  it("sends the stored token with its requests", async () => {
    renderPage(<Dashboard />)
    await waitFor(() =>
      expect(
        (global.fetch as ReturnType<typeof vi.fn>).mock.calls.length,
      ).toBeGreaterThan(0),
    )
    const [, init] = (global.fetch as ReturnType<typeof vi.fn>).mock.calls[0]
    expect(init.headers.Authorization).toBe("Bearer a-token")
  })

  it("discovers which metrics the chosen agent has reported", async () => {
    renderPage(<Dashboard />)
    await waitFor(() =>
      expect(
        (global.fetch as ReturnType<typeof vi.fn>).mock.calls.some(([url]) =>
          String(url).includes("agent_metrics"),
        ),
      ).toBe(true),
    )
    expect(await screen.findByText(/throughput/i)).toBeInTheDocument()
  })

  it("offers a way to search the metrics when there are many", async () => {
    renderPage(<Dashboard />)
    expect(
      await screen.findByPlaceholderText(/search metrics/i),
    ).toBeInTheDocument()
  })

  it("narrows the metric list as the search is typed", async () => {
    const user = userEvent.setup()
    renderPage(<Dashboard />)

    await screen.findByText(/throughput/i)
    await user.type(screen.getByPlaceholderText(/search metrics/i), "latenc")

    await waitFor(() => expect(screen.queryByText(/throughput/i)).toBeNull())
    expect(screen.getByText(/latency/i)).toBeInTheDocument()
  })

  it("says so plainly when the window holds no data", async () => {
    global.fetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url.includes("agent_details")) return respondWith(agents)
      if (url.includes("agent_metrics")) return respondWith({ metrics: [] })
      return respondWith({ agent_id: "ap-001", window_minutes: 5, series: [] })
    }) as unknown as typeof fetch

    renderPage(<Dashboard />)
    expect(
      await screen.findByText(/no data in this window/i),
    ).toBeInTheDocument()
  })

  it("reports a failure rather than showing an empty chart", async () => {
    global.fetch = vi.fn(async () =>
      respondWith({ detail: "unavailable" }, false),
    ) as unknown as typeof fetch

    renderPage(<Dashboard />)
    expect(await screen.findByText(/failed/i)).toBeInTheDocument()
  })

  it("explains that signing in is needed when no token is stored", async () => {
    localStorage.clear()
    renderPage(<Dashboard />)
    expect(await screen.findByText(/no token found/i)).toBeInTheDocument()
  })
})
