/**
 * Tests for the authentication hook.
 *
 * The hook decides whether a visitor is treated as logged in, where the token
 * is kept, and what happens on logout. It also keeps two storage keys in step
 * for older parts of the interface, which is easy to break silently.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { act, renderHook, waitFor } from "@testing-library/react"
import type { ReactNode } from "react"
import { beforeEach, describe, expect, it, vi } from "vitest"

const navigate = vi.fn()

vi.mock("@tanstack/react-router", () => ({
  useNavigate: () => navigate,
}))

vi.mock("../src/client", async () => {
  const actual = await vi.importActual<Record<string, unknown>>("../src/client")
  return {
    ...actual,
    LoginService: { loginAccessToken: vi.fn() },
    UsersService: {
      registerUser: vi.fn(() => Promise.resolve({})),
      readUserMe: vi.fn(() =>
        Promise.resolve({ email: "someone@example.com" }),
      ),
    },
  }
})

import { LoginService } from "../src/client"
import useAuth, { isLoggedIn } from "../src/hooks/useAuth"

const wrapper = ({ children }: { children: ReactNode }) => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  )
}

describe("recognising a logged in visitor", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("reports nobody logged in when no token is stored", () => {
    expect(isLoggedIn()).toBe(false)
  })

  it("recognises a token stored under the current key", () => {
    localStorage.setItem("token", "a-token")
    expect(isLoggedIn()).toBe(true)
  })

  it("recognises a token stored under the older key", () => {
    localStorage.setItem("access_token", "a-token")
    expect(isLoggedIn()).toBe(true)
  })
})

describe("logging in", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("stores the token under both keys so older code keeps working", async () => {
    ;(
      LoginService.loginAccessToken as ReturnType<typeof vi.fn>
    ).mockResolvedValue({
      access_token: "a-new-token",
    })

    const { result } = renderHook(() => useAuth(), { wrapper })
    await act(async () => {
      result.current.loginMutation.mutate({
        username: "someone@example.com",
        password: "testing1234",
      } as never)
    })

    await waitFor(() => {
      expect(localStorage.getItem("token")).toBe("a-new-token")
      expect(localStorage.getItem("access_token")).toBe("a-new-token")
    })
  })

  it("reports the reason when the credentials are refused", async () => {
    ;(
      LoginService.loginAccessToken as ReturnType<typeof vi.fn>
    ).mockRejectedValue({
      body: { detail: "Incorrect username or password" },
    })

    const { result } = renderHook(() => useAuth(), { wrapper })
    await act(async () => {
      result.current.loginMutation.mutate({
        username: "someone@example.com",
        password: "wrong",
      } as never)
    })

    await waitFor(() =>
      expect(result.current.error).toBe("Incorrect username or password"),
    )
  })

  it("clears a reported error when asked", async () => {
    ;(
      LoginService.loginAccessToken as ReturnType<typeof vi.fn>
    ).mockRejectedValue({
      body: { detail: "Incorrect username or password" },
    })

    const { result } = renderHook(() => useAuth(), { wrapper })
    await act(async () => {
      result.current.loginMutation.mutate({
        username: "someone@example.com",
        password: "wrong",
      } as never)
    })
    await waitFor(() => expect(result.current.error).not.toBeNull())

    act(() => result.current.resetError())
    await waitFor(() => expect(result.current.error).toBeNull())
  })
})

describe("logging out", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.setItem("token", "a-token")
    localStorage.setItem("access_token", "a-token")
  })

  it("removes the token from both keys", async () => {
    const { result } = renderHook(() => useAuth(), { wrapper })
    await act(async () => {
      await result.current.logout()
    })

    expect(localStorage.getItem("token")).toBeNull()
    expect(localStorage.getItem("access_token")).toBeNull()
  })

  it("returns the visitor to the login page", async () => {
    const { result } = renderHook(() => useAuth(), { wrapper })
    await act(async () => {
      await result.current.logout()
    })

    expect(navigate).toHaveBeenCalledWith({ to: "/login" })
  })
})
