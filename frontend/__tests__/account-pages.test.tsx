/**
 * Tests for the pages that create and recover an account.
 *
 * All three send something to the backend on submit, and all three are places
 * where a fault is felt immediately: a visitor who cannot register, or a user
 * locked out of an account they cannot recover.
 */
import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

const navigate = vi.fn()

vi.mock("@tanstack/react-router", () => ({
  createFileRoute: () => (options: unknown) => options,
  Link: ({ children, ...rest }: { children: React.ReactNode }) => (
    <a {...rest}>{children}</a>
  ),
  redirect: (options: unknown) => options,
  useNavigate: () => navigate,
}))

vi.mock("../src/client", async () => {
  const actual = await vi.importActual<Record<string, unknown>>("../src/client")
  return {
    ...actual,
    LoginService: {
      recoverPassword: vi.fn(() => Promise.resolve({})),
      resetPassword: vi.fn(() => Promise.resolve({})),
    },
    UsersService: {
      registerUser: vi.fn(() => Promise.resolve({})),
      readUserMe: vi.fn(() => Promise.resolve({})),
    },
  }
})

import { LoginService, UsersService } from "../src/client"
import { Route as RecoverRoute } from "../src/routes/recover-password"
import { Route as ResetRoute } from "../src/routes/reset-password"
import { Route as SignUpRoute } from "../src/routes/signup"
import { renderPage } from "./support/render"

const componentOf = (route: unknown) =>
  (route as { component: () => JSX.Element }).component

const SignUp = componentOf(SignUpRoute)
const RecoverPassword = componentOf(RecoverRoute)
const ResetPassword = componentOf(ResetRoute)

describe("the signup form", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  const fill = async (
    user: ReturnType<typeof userEvent.setup>,
    overrides: Record<string, string> = {},
  ) => {
    const values = {
      first: "Ada",
      last: "Lovelace",
      email: "someone@example.com",
      password: "testing1234",
      ...overrides,
    }
    await user.type(screen.getByPlaceholderText(/first name/i), values.first)
    await user.type(screen.getByPlaceholderText(/last name/i), values.last)
    await user.type(screen.getByPlaceholderText(/^email$/i), values.email)
    await user.selectOptions(screen.getByRole("combobox"), "United Kingdom")
    await user.type(screen.getByPlaceholderText(/^password$/i), values.password)
    await user.click(screen.getByRole("checkbox"))
  }

  it("asks for the details an account needs", () => {
    renderPage(<SignUp />)
    expect(screen.getByPlaceholderText(/first name/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/last name/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/^email$/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/phone number/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/organisation/i)).toBeInTheDocument()
    expect(screen.getByRole("combobox")).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/^password$/i)).toBeInTheDocument()
    expect(screen.getByRole("checkbox")).toBeInTheDocument()
  })

  it("registers the account when the form is complete", async () => {
    const user = userEvent.setup()
    renderPage(<SignUp />)
    await fill(user)
    await user.click(screen.getByRole("button", { name: /sign up/i }))
    await waitFor(() => expect(UsersService.registerUser).toHaveBeenCalled())
    const body = (UsersService.registerUser as ReturnType<typeof vi.fn>).mock
      .calls[0][0].requestBody
    expect(body.first_name).toBe("Ada")
    expect(body.country).toBe("United Kingdom")
    expect(body).not.toHaveProperty("acknowledged")
  })

  it("refuses to register without the acknowledgement", async () => {
    const user = userEvent.setup()
    renderPage(<SignUp />)
    await fill(user)
    await user.click(screen.getByRole("checkbox"))
    await user.click(screen.getByRole("button", { name: /sign up/i }))
    expect(
      await screen.findByText(/privacy notice/i, { selector: "div" }),
    ).toBeInTheDocument()
    expect(UsersService.registerUser).not.toHaveBeenCalled()
  })

  it("refuses a password shorter than eight characters", async () => {
    const user = userEvent.setup()
    renderPage(<SignUp />)
    await fill(user, { password: "short" })
    await user.click(screen.getByRole("button", { name: /sign up/i }))
    expect(
      await screen.findByText(/at least 8 characters/i),
    ).toBeInTheDocument()
    expect(UsersService.registerUser).not.toHaveBeenCalled()
  })

  it("refuses an address that is not an email", async () => {
    const user = userEvent.setup()
    renderPage(<SignUp />)
    await fill(user, { email: "not-an-email" })
    await user.click(screen.getByRole("button", { name: /sign up/i }))
    await waitFor(() =>
      expect(UsersService.registerUser).not.toHaveBeenCalled(),
    )
  })

  it("requires a country", async () => {
    const user = userEvent.setup()
    renderPage(<SignUp />)
    await user.type(screen.getByPlaceholderText(/first name/i), "Ada")
    await user.type(screen.getByPlaceholderText(/last name/i), "Lovelace")
    await user.type(
      screen.getByPlaceholderText(/^email$/i),
      "someone@example.com",
    )
    await user.type(screen.getByPlaceholderText(/^password$/i), "testing1234")
    await user.click(screen.getByRole("checkbox"))
    await user.click(screen.getByRole("button", { name: /sign up/i }))
    expect(await screen.findByText(/country is required/i)).toBeInTheDocument()
  })

  it("can show the password while typing it", async () => {
    const user = userEvent.setup()
    renderPage(<SignUp />)
    const password = screen.getByPlaceholderText(/^password$/i)
    expect(password).toHaveAttribute("type", "password")
    await user.click(screen.getByRole("button", { name: /show password/i }))
    expect(password).toHaveAttribute("type", "text")
  })

  it("offers a way back to the login page", () => {
    renderPage(<SignUp />)
    expect(screen.getByText(/already have an account/i)).toBeInTheDocument()
  })
})

describe("the password recovery form", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("asks for the address the account was registered with", () => {
    renderPage(<RecoverPassword />)
    expect(screen.getByPlaceholderText(/email/i)).toBeInTheDocument()
  })

  it("requests a reset for the address given", async () => {
    const user = userEvent.setup()
    renderPage(<RecoverPassword />)

    await user.type(
      screen.getByPlaceholderText(/email/i),
      "someone@example.com",
    )
    await user.click(screen.getByRole("button", { name: /continue/i }))

    await waitFor(() =>
      expect(LoginService.recoverPassword).toHaveBeenCalledWith({
        email: "someone@example.com",
      }),
    )
  })

  it("refuses an address that is not an email", async () => {
    const user = userEvent.setup()
    renderPage(<RecoverPassword />)

    await user.type(screen.getByPlaceholderText(/email/i), "not-an-email")
    await user.click(screen.getByRole("button", { name: /continue/i }))

    await waitFor(() =>
      expect(LoginService.recoverPassword).not.toHaveBeenCalled(),
    )
  })
})

describe("the password reset form", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    window.history.pushState({}, "", "/reset-password?token=a-reset-token")
  })

  it("asks for the new password twice", () => {
    renderPage(<ResetPassword />)
    expect(screen.getAllByPlaceholderText(/password/i).length).toBe(2)
  })

  it("sends the new password with the token from the link", async () => {
    const user = userEvent.setup()
    renderPage(<ResetPassword />)

    const fields = screen.getAllByPlaceholderText(/password/i)
    await user.type(fields[0], "replacement1234")
    await user.type(fields[1], "replacement1234")
    await user.click(screen.getByRole("button", { name: /reset password/i }))

    await waitFor(() =>
      expect(LoginService.resetPassword).toHaveBeenCalledWith({
        requestBody: {
          new_password: "replacement1234",
          token: "a-reset-token",
        },
      }),
    )
  })

  it("refuses a confirmation that does not match", async () => {
    const user = userEvent.setup()
    renderPage(<ResetPassword />)

    const fields = screen.getAllByPlaceholderText(/password/i)
    await user.type(fields[0], "replacement1234")
    await user.type(fields[1], "something-else")
    await user.click(screen.getByRole("button", { name: /reset password/i }))

    expect(await screen.findByText(/do not match/i)).toBeInTheDocument()
    expect(LoginService.resetPassword).not.toHaveBeenCalled()
  })

  it("sends nothing when the link carries no token", async () => {
    window.history.pushState({}, "", "/reset-password")
    const user = userEvent.setup()
    renderPage(<ResetPassword />)

    const fields = screen.getAllByPlaceholderText(/password/i)
    await user.type(fields[0], "replacement1234")
    await user.type(fields[1], "replacement1234")
    await user.click(screen.getByRole("button", { name: /reset password/i }))

    await waitFor(() =>
      expect(LoginService.resetPassword).not.toHaveBeenCalled(),
    )
  })
})
