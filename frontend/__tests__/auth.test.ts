/**
 * Tests for the token handling in src/lib/auth.ts.
 *
 * This module decides where a token is kept, when it is considered expired,
 * and when a refresh is attempted. A fault here logs everyone out, or worse,
 * keeps them logged in with a token the backend has stopped honouring.
 */

const makeToken = (payload: Record<string, unknown>) => {
  const encode = (value: unknown) =>
    btoa(JSON.stringify(value))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "")
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(payload)}.signature`
}

const loadModule = async () => {
  vi.resetModules()
  return await import("../src/lib/auth")
}

describe("token storage", () => {
  it("reports no token when nothing is stored", async () => {
    const auth = await loadModule()
    expect(auth.getToken()).toBe("")
  })

  it("returns a saved token", async () => {
    const auth = await loadModule()
    auth.saveToken("a-token")
    expect(auth.getToken()).toBe("a-token")
  })

  it("reads a token stored under any of the accepted keys", async () => {
    const auth = await loadModule()
    localStorage.setItem("access_token", "legacy-token")
    expect(auth.getToken()).toBe("legacy-token")
  })

  it("clears every stored key rather than only the one it writes", async () => {
    const auth = await loadModule()
    localStorage.setItem("jwt", "one")
    localStorage.setItem("access_token", "two")
    localStorage.setItem("token", "three")
    auth.clearToken()
    expect(auth.getToken()).toBe("")
  })

  it("ignores an empty token rather than storing it", async () => {
    const auth = await loadModule()
    auth.saveToken("")
    expect(auth.getToken()).toBe("")
  })
})

describe("refreshing an access token", () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it("stores the token returned by the backend", async () => {
    const auth = await loadModule()
    const replacement = makeToken({
      sub: "someone",
      exp: Date.now() / 1000 + 3600,
    })
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: replacement }),
    }) as unknown as typeof fetch

    const result = await auth.refreshAccessToken()
    expect(result).toBe(replacement)
    expect(auth.getToken()).toBe(replacement)
  })

  it("clears the stored token when the refresh is refused", async () => {
    const auth = await loadModule()
    auth.saveToken("stale-token")
    global.fetch = vi
      .fn()
      .mockResolvedValue({ ok: false }) as unknown as typeof fetch

    const result = await auth.refreshAccessToken()
    expect(result).toBeNull()
    expect(auth.getToken()).toBe("")
  })

  it("clears the stored token when the request itself fails", async () => {
    const auth = await loadModule()
    auth.saveToken("stale-token")
    global.fetch = vi
      .fn()
      .mockRejectedValue(new Error("network down")) as unknown as typeof fetch

    expect(await auth.refreshAccessToken()).toBeNull()
    expect(auth.getToken()).toBe("")
  })

  it("rejects a response with no usable token", async () => {
    const auth = await loadModule()
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: "short" }),
    }) as unknown as typeof fetch

    expect(await auth.refreshAccessToken()).toBeNull()
  })

  it("performs one request when several refreshes are requested at once", async () => {
    const auth = await loadModule()
    const replacement = makeToken({
      sub: "someone",
      exp: Date.now() / 1000 + 3600,
    })
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: replacement }),
    })
    global.fetch = fetchMock as unknown as typeof fetch

    await Promise.all([
      auth.refreshAccessToken(),
      auth.refreshAccessToken(),
      auth.refreshAccessToken(),
    ])

    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})

describe("logging in", () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it("stores the token returned on success", async () => {
    const auth = await loadModule()
    const token = makeToken({ sub: "someone", exp: Date.now() / 1000 + 3600 })
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: token }),
    }) as unknown as typeof fetch

    await auth.login("someone@example.com", "testing1234")
    expect(auth.getToken()).toBe(token)
  })

  it("raises when the credentials are refused", async () => {
    const auth = await loadModule()
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      text: async () => "Incorrect username or password",
    }) as unknown as typeof fetch

    await expect(auth.login("someone@example.com", "wrong")).rejects.toThrow(
      "login failed",
    )
  })

  it("raises when the response carries no token", async () => {
    const auth = await loadModule()
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({}),
    }) as unknown as typeof fetch

    await expect(
      auth.login("someone@example.com", "testing1234"),
    ).rejects.toThrow("missing access_token")
  })
})

describe("the API address", () => {
  it("is taken from the build configuration rather than fixed in code", async () => {
    const auth = await loadModule()
    expect(auth.API_BASE).toBe("http://localhost:8888/api/v1")
    expect(auth.API_BASE.startsWith(import.meta.env.VITE_API_URL)).toBe(true)
  })
})
