/**
 * Tests for the account settings components.
 *
 * Changing a password and deleting an account are both irreversible from the
 * user's point of view, so the validation in front of them matters as much as
 * the request behind them.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

const navigate = vi.fn()
const logout = vi.fn()

vi.mock("@tanstack/react-router", () => ({
  Link: ({
    children,
    to,
    ...rest
  }: { children: React.ReactNode; to?: string }) => (
    <a href={to} {...rest}>
      {children}
    </a>
  ),
  useNavigate: () => navigate,
}))

vi.mock("../src/hooks/useAuth", () => ({
  default: () => ({
    logout,
    user: { username: "someone@example.com", roles: "{user}" },
  }),
  isLoggedIn: () => true,
}))

vi.mock("../src/client", async () => {
  const actual = await vi.importActual<Record<string, unknown>>("../src/client")
  return {
    ...actual,
    UsersService: {
      updatePasswordMe: vi.fn(() => Promise.resolve({})),
      deleteUserMe: vi.fn(() => Promise.resolve({})),
      readUserMe: vi.fn(() =>
        Promise.resolve({ email: "someone@example.com" }),
      ),
    },
  }
})

import { UsersService } from "../src/client"
import UserMenu from "../src/components/Common/UserMenu"
import ChangePassword from "../src/components/UserSettings/ChangePassword"
import { renderPage } from "./support/render"

describe("changing a password", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("asks for the current password and the new one twice", () => {
    renderPage(<ChangePassword />)
    expect(screen.getByLabelText(/current password/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^set password/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument()
  })

  it("sends the change when the form is complete", async () => {
    const user = userEvent.setup()
    renderPage(<ChangePassword />)

    await user.type(screen.getByLabelText(/current password/i), "testing1234")
    await user.type(screen.getByLabelText(/^set password/i), "replacement1234")
    await user.type(
      screen.getByLabelText(/confirm password/i),
      "replacement1234",
    )
    await user.click(screen.getByRole("button", { name: /save/i }))

    await waitFor(() =>
      expect(UsersService.updatePasswordMe).toHaveBeenCalled(),
    )
  })

  it("refuses a confirmation that does not match", async () => {
    const user = userEvent.setup()
    renderPage(<ChangePassword />)

    await user.type(screen.getByLabelText(/current password/i), "testing1234")
    await user.type(screen.getByLabelText(/^set password/i), "replacement1234")
    await user.type(
      screen.getByLabelText(/confirm password/i),
      "something-else",
    )
    await user.click(screen.getByRole("button", { name: /save/i }))

    expect(await screen.findByText(/do not match/i)).toBeInTheDocument()
    expect(UsersService.updatePasswordMe).not.toHaveBeenCalled()
  })

  it("refuses a new password shorter than eight characters", async () => {
    const user = userEvent.setup()
    renderPage(<ChangePassword />)

    await user.type(screen.getByLabelText(/current password/i), "testing1234")
    await user.type(screen.getByLabelText(/^set password/i), "short")
    await user.type(screen.getByLabelText(/confirm password/i), "short")
    await user.click(screen.getByRole("button", { name: /save/i }))

    expect(
      await screen.findByText(/at least 8 characters/i),
    ).toBeInTheDocument()
    expect(UsersService.updatePasswordMe).not.toHaveBeenCalled()
  })
})

describe("the user menu", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  // The menu is hidden below the medium breakpoint, and jsdom applies that
  // rule, so the elements are queried the way an assistive technology would
  // reach them rather than by visible role.
  it("offers a way to log out", async () => {
    const user = userEvent.setup()
    renderPage(<UserMenu />)

    await user.click(screen.getByLabelText("Options"))
    expect(await screen.findByText(/log out/i)).toBeInTheDocument()
  })

  it("logs the user out when chosen", async () => {
    const user = userEvent.setup()
    renderPage(<UserMenu />)

    await user.click(screen.getByLabelText("Options"))
    // The hidden container leaves the item with pointer events disabled in
    // jsdom, so the event is dispatched directly rather than simulated.
    fireEvent.click(await screen.findByText(/log out/i))

    expect(logout).toHaveBeenCalled()
  })

  it("offers the profile link", async () => {
    const user = userEvent.setup()
    renderPage(<UserMenu />)
    await user.click(screen.getByLabelText("Options"))
    expect(await screen.findByText(/my profile/i)).toBeInTheDocument()
  })
})

describe("the profile link", () => {
  it("points at the settings page from anywhere, not relative to the current page", async () => {
    const user = userEvent.setup()
    renderPage(<UserMenu />)
    await user.click(screen.getByLabelText("Options"))
    const link = (await screen.findByText(/my profile/i)).closest("a")
    expect(link).toHaveAttribute("href", "/settings")
  })
})
