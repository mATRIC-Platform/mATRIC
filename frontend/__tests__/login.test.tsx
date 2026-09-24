/**
 * Tests for the login page.
 *
 * This is the first thing every user meets, and the only page whose failure
 * locks everyone out. The tests cover what the form accepts, what it sends,
 * and what it does with each kind of answer.
 */
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

vi.mock("@tanstack/react-router", () => ({
  createFileRoute: () => (options: unknown) => options,
  Link: ({ children, ...rest }: { children: React.ReactNode }) => (
    <a {...rest}>{children}</a>
  ),
  redirect: (options: unknown) => options,
  useNavigate: () => vi.fn(),
}))

import { Route } from "../src/routes/login"
import { renderPage } from "./support/render"

const Login = (Route as unknown as { component: () => JSX.Element }).component

describe("the login form", () => {
  beforeEach(() => {
    global.fetch = vi.fn() as unknown as typeof fetch
  })

  it("asks for an email address and a password", () => {
    renderPage(<Login />)
    expect(screen.getByPlaceholderText(/email/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/password/i)).toBeInTheDocument()
  })

  it("offers a way to recover a forgotten password", () => {
    renderPage(<Login />)
    expect(screen.getByText(/forgot password/i)).toBeInTheDocument()
  })

  it("refuses to submit an address that is not an email", async () => {
    const user = userEvent.setup()
    renderPage(<Login />)

    await user.type(screen.getByPlaceholderText(/email/i), "not-an-email")
    await user.type(screen.getByPlaceholderText(/password/i), "testing1234")
    await user.click(screen.getByRole("button", { name: /log in/i }))

    await waitFor(() => expect(global.fetch).not.toHaveBeenCalled())
  })

  it("sends the credentials as an OAuth2 form body", async () => {
    const user = userEvent.setup()
    ;(global.fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: "a".repeat(40) }),
    })

    renderPage(<Login />)
    await user.type(
      screen.getByPlaceholderText(/email/i),
      "someone@example.com",
    )
    await user.type(screen.getByPlaceholderText(/password/i), "testing1234")
    await user.click(screen.getByRole("button", { name: /log in/i }))

    await waitFor(() => expect(global.fetch).toHaveBeenCalled())
    const [url, init] = (global.fetch as unknown as ReturnType<typeof vi.fn>)
      .mock.calls[0]
    expect(url).toContain("/api/v1/token/")
    expect(url).toContain("login_type=user")
    expect(init.body).toContain("username=someone%40example.com")
    expect(init.body).toContain("grant_type=password")
  })

  it("stores the token it is given", async () => {
    const user = userEvent.setup()
    const token = "a".repeat(40)
    ;(global.fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      json: async () => ({ access_token: token }),
    })

    renderPage(<Login />)
    await user.type(
      screen.getByPlaceholderText(/email/i),
      "someone@example.com",
    )
    await user.type(screen.getByPlaceholderText(/password/i), "testing1234")
    await user.click(screen.getByRole("button", { name: /log in/i }))

    await waitFor(() =>
      expect(localStorage.getItem("access_token")).toBe(token),
    )
  })

  it("shows the reason when the credentials are refused", async () => {
    const user = userEvent.setup()
    ;(global.fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ detail: "Incorrect username or password" }),
    })

    renderPage(<Login />)
    await user.type(
      screen.getByPlaceholderText(/email/i),
      "someone@example.com",
    )
    await user.type(screen.getByPlaceholderText(/password/i), "wrong-password")
    await user.click(screen.getByRole("button", { name: /log in/i }))

    expect(
      await screen.findByText(/incorrect username or password/i),
    ).toBeInTheDocument()
  })

  it("reports a response that carries no token rather than appearing to succeed", async () => {
    const user = userEvent.setup()
    ;(global.fetch as unknown as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      json: async () => ({}),
    })

    renderPage(<Login />)
    await user.type(
      screen.getByPlaceholderText(/email/i),
      "someone@example.com",
    )
    await user.type(screen.getByPlaceholderText(/password/i), "testing1234")
    await user.click(screen.getByRole("button", { name: /log in/i }))

    expect(await screen.findByText(/no access token/i)).toBeInTheDocument()
  })
})
