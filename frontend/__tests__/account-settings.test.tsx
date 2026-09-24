/**
 * Tests for the remaining account settings components.
 *
 * Between them these let a user see and amend their own details, change the
 * appearance of the interface, and delete their account outright.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

const logout = vi.fn()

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

vi.mock("../src/hooks/useAuth", () => ({
  default: () => ({
    logout,
    user: {
      username: "someone@example.com",
      roles: "{user}",
      first_name: "Ada",
      last_name: "Lovelace",
      phone: "",
      organisation: "University of Bristol",
      country: "United Kingdom",
      created_at: "2026-01-15T10:00:00Z",
      is_active: true,
    },
  }),
  isLoggedIn: () => true,
}))

vi.mock("../src/client", async () => {
  const actual = await vi.importActual<Record<string, unknown>>("../src/client")
  return {
    ...actual,
    UsersService: {
      updateUserMe: vi.fn(() => Promise.resolve({})),
      deleteUserMe: vi.fn(() => Promise.resolve({})),
      readUserMe: vi.fn(() => Promise.resolve({})),
    },
  }
})

import { UsersService } from "../src/client"
import UserInformation from "../src/components/UserSettings/UserInformation"
import { Route as SettingsRoute } from "../src/routes/_layout/settings"
import { renderPage } from "./support/render"

describe("viewing and amending your own details", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("shows the details the account currently has", () => {
    renderPage(<UserInformation />)
    expect(screen.getByText("someone@example.com")).toBeInTheDocument()
    expect(screen.getByText("Ada")).toBeInTheDocument()
    expect(screen.getByText("Lovelace")).toBeInTheDocument()
    expect(screen.getByText("University of Bristol")).toBeInTheDocument()
    expect(screen.getByText("United Kingdom")).toBeInTheDocument()
  })

  it("says when an optional detail was not given", () => {
    renderPage(<UserInformation />)
    expect(screen.getByText("Not given")).toBeInTheDocument()
  })

  it("shows when the account was created", () => {
    renderPage(<UserInformation />)
    expect(screen.getByText(/january 2026/i)).toBeInTheDocument()
  })

  it("offers editing rather than presenting an editable form immediately", () => {
    renderPage(<UserInformation />)
    expect(screen.getByRole("button", { name: /edit/i })).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: /save/i })).toBeNull()
  })

  it("reveals the fields when editing begins", async () => {
    const user = userEvent.setup()
    renderPage(<UserInformation />)
    await user.click(screen.getByRole("button", { name: /edit/i }))
    expect(screen.getByDisplayValue("Ada")).toBeInTheDocument()
    expect(screen.getByRole("combobox")).toHaveValue("United Kingdom")
    expect(screen.getByRole("button", { name: /save/i })).toBeInTheDocument()
  })

  it("never offers the address for editing", async () => {
    const user = userEvent.setup()
    renderPage(<UserInformation />)
    await user.click(screen.getByRole("button", { name: /edit/i }))
    expect(screen.queryByDisplayValue("someone@example.com")).toBeNull()
    expect(screen.getByText("someone@example.com")).toBeInTheDocument()
  })

  it("does not send anything merely because editing began", async () => {
    const user = userEvent.setup()
    renderPage(<UserInformation />)
    await user.click(screen.getByRole("button", { name: /edit/i }))
    expect(UsersService.updateUserMe).not.toHaveBeenCalled()
  })

  it("saves an amended organisation", async () => {
    const user = userEvent.setup()
    renderPage(<UserInformation />)
    await user.click(screen.getByRole("button", { name: /edit/i }))
    const organisation = screen.getByDisplayValue("University of Bristol")
    await user.clear(organisation)
    await user.type(organisation, "Somewhere else")
    await user.click(screen.getByRole("button", { name: /save/i }))
    await waitFor(() => expect(UsersService.updateUserMe).toHaveBeenCalled())
    const body = (UsersService.updateUserMe as ReturnType<typeof vi.fn>).mock
      .calls[0][0].requestBody
    expect(body.organisation).toBe("Somewhere else")
    expect(body.phone).toBeNull()
  })

  it("refuses to save without a first name", async () => {
    const user = userEvent.setup()
    renderPage(<UserInformation />)
    await user.click(screen.getByRole("button", { name: /edit/i }))
    await user.clear(screen.getByDisplayValue("Ada"))
    expect(screen.getByRole("button", { name: /save/i })).toBeDisabled()
  })

  it("returns to the read only view after a successful save", async () => {
    const user = userEvent.setup()
    renderPage(<UserInformation />)
    await user.click(screen.getByRole("button", { name: /edit/i }))
    const organisation = screen.getByDisplayValue("University of Bristol")
    await user.clear(organisation)
    await user.type(organisation, "Somewhere else")
    await user.click(screen.getByRole("button", { name: /save/i }))
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: /cancel/i })).toBeNull(),
    )
  })

  it("abandons the changes when cancelled", async () => {
    const user = userEvent.setup()
    renderPage(<UserInformation />)
    await user.click(screen.getByRole("button", { name: /edit/i }))
    await user.click(screen.getByRole("button", { name: /cancel/i }))
    expect(screen.queryByRole("button", { name: /cancel/i })).toBeNull()
    expect(UsersService.updateUserMe).not.toHaveBeenCalled()
  })
})

describe("the settings page", () => {
  it("does not offer account deletion", () => {
    const Settings = (
      SettingsRoute as unknown as { component: () => JSX.Element }
    ).component
    renderPage(<Settings />)
    expect(screen.queryByText(/danger zone/i)).toBeNull()
    expect(screen.getByRole("tab", { name: /my profile/i })).toBeInTheDocument()
    expect(screen.getByRole("tab", { name: /password/i })).toBeInTheDocument()
    expect(screen.queryByRole("tab", { name: /appearance/i })).toBeNull()
    expect(screen.getAllByRole("tab")).toHaveLength(2)
  })
})
