/**
 * Tests for the fetch wrapper in src/token-persist.ts.
 *
 * The wrapper attaches the bearer token to API calls, captures any token an
 * API response carries, and retries once after refreshing when the API answers
 * 401. It is invisible when it works and confusing when it does not, since a
 * fault appears as random logouts or as requests that never carry credentials.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

const API = "http://localhost:8888"

const jsonResponse = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  })

const install = async (underlying: ReturnType<typeof vi.fn>) => {
  window.fetch = underlying as unknown as typeof fetch
  vi.resetModules()
  await import("../src/token-persist")
  return window.fetch
}

describe("attaching credentials", () => {
  let original: typeof fetch

  beforeEach(() => {
    original = window.fetch
  })

  afterEach(() => {
    window.fetch = original
  })

  it("adds the stored token to an API request", async () => {
    const underlying = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 200 }))
    localStorage.setItem("jwt", "a-stored-token")
    const wrapped = await install(underlying)

    await wrapped(`${API}/api/v1/users/me`)

    const [, init] = underlying.mock.calls[0]
    expect(new Headers(init.headers).get("Authorization")).toBe(
      "Bearer a-stored-token",
    )
  })

  it("leaves a request alone when no token is stored", async () => {
    const underlying = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 200 }))
    const wrapped = await install(underlying)

    await wrapped(`${API}/api/v1/users/me`)

    const [, init] = underlying.mock.calls[0]
    expect(init?.headers).toBeUndefined()
  })

  it("does not send credentials to addresses outside the API", async () => {
    const underlying = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 200 }))
    localStorage.setItem("jwt", "a-stored-token")
    const wrapped = await install(underlying)

    await wrapped("https://example.com/something")

    const [, init] = underlying.mock.calls[0]
    expect(init?.headers).toBeUndefined()
  })

  it("respects an Authorization header the caller set itself", async () => {
    const underlying = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 200 }))
    localStorage.setItem("jwt", "a-stored-token")
    const wrapped = await install(underlying)

    await wrapped(`${API}/api/v1/users/me`, {
      headers: { Authorization: "Bearer a-caller-supplied-token" },
    })

    const [, init] = underlying.mock.calls[0]
    expect(new Headers(init.headers).get("Authorization")).toBe(
      "Bearer a-caller-supplied-token",
    )
  })
})

describe("capturing a token from a response", () => {
  let original: typeof fetch

  beforeEach(() => {
    original = window.fetch
  })

  afterEach(() => {
    window.fetch = original
  })

  it("stores a token returned in the body", async () => {
    const token = "a".repeat(40)
    const underlying = vi
      .fn()
      .mockResolvedValue(jsonResponse({ access_token: token }))
    const wrapped = await install(underlying)

    await wrapped(`${API}/api/v1/token`)

    expect(localStorage.getItem("jwt")).toBe(token)
  })

  it("ignores a value too short to be a token", async () => {
    const underlying = vi
      .fn()
      .mockResolvedValue(jsonResponse({ access_token: "short" }))
    const wrapped = await install(underlying)

    await wrapped(`${API}/api/v1/token`)

    expect(localStorage.getItem("jwt")).toBeNull()
  })

  it("leaves the response readable by the caller", async () => {
    const token = "a".repeat(40)
    const underlying = vi
      .fn()
      .mockResolvedValue(jsonResponse({ access_token: token }))
    const wrapped = await install(underlying)

    const response = await wrapped(`${API}/api/v1/token`)

    await expect(response.json()).resolves.toEqual({ access_token: token })
  })
})

describe("recovering from an expired token", () => {
  let original: typeof fetch

  beforeEach(() => {
    original = window.fetch
  })

  afterEach(() => {
    window.fetch = original
  })

  it("refreshes and retries once when the API answers 401", async () => {
    const replacement = "b".repeat(40)
    localStorage.setItem("jwt", "an-expired-token")

    const underlying = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(jsonResponse({ access_token: replacement }))
      .mockResolvedValueOnce(new Response(null, { status: 200 }))
    const wrapped = await install(underlying)

    const response = await wrapped(`${API}/api/v1/users/me`)

    expect(response.status).toBe(200)
    expect(underlying.mock.calls.length).toBeGreaterThanOrEqual(3)
  })

  it("does not retry a failed authentication attempt", async () => {
    const underlying = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 401 }))
    const wrapped = await install(underlying)

    await wrapped(`${API}/api/v1/token`, { method: "POST" })

    expect(underlying).toHaveBeenCalledTimes(1)
  })

  it("gives up rather than looping when the refresh also fails", async () => {
    localStorage.setItem("jwt", "an-expired-token")
    const underlying = vi
      .fn()
      .mockResolvedValue(new Response(null, { status: 401 }))
    const wrapped = await install(underlying)

    const response = await wrapped(`${API}/api/v1/users/me`)

    expect(response.status).toBe(401)
  })
})
