/**
 * Tests for the administrative dialogs.
 *
 * Creating, amending and removing accounts are the operations that decide who
 * can reach the platform, so the validation in front of them and the requests
 * behind them both matter.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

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
  useNavigate: () => vi.fn(),
}))

vi.mock("../src/client", async () => {
  const actual = await vi.importActual<Record<string, unknown>>("../src/client")
  return {
    ...actual,
    UsersService: {
      createUser: vi.fn(() => Promise.resolve({})),
      updateUser: vi.fn(() => Promise.resolve({})),
      deleteUser: vi.fn(() => Promise.resolve({})),
      readUserMe: vi.fn(() => Promise.resolve({})),
    },
  }
})

import { UsersService } from "../src/client"
import AddUser from "../src/components/Admin/AddUser"
import EditUser from "../src/components/Admin/EditUser"
import DeleteAlert from "../src/components/Common/DeleteAlert"
import { renderPage } from "./support/render"

const existingUser = {
  username: "someone@example.com",
  roles: "{user}",
  first_name: "Ada",
  last_name: "Lovelace",
  is_active: true,
}

describe("adding a user", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("is not shown until it is opened", () => {
    renderPage(<AddUser isOpen={false} onClose={vi.fn()} />)
    expect(screen.queryByText(/add user/i)).toBeNull()
  })

  it("asks for the details an account needs", () => {
    renderPage(<AddUser isOpen onClose={vi.fn()} />)
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/^set password/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/confirm password/i)).toBeInTheDocument()
  })

  it("creates the account when the form is complete", async () => {
    const user = userEvent.setup()
    renderPage(<AddUser isOpen onClose={vi.fn()} />)

    await user.type(screen.getByLabelText(/email/i), "new@example.com")
    await user.type(screen.getByLabelText(/^set password/i), "testing1234")
    await user.type(screen.getByLabelText(/confirm password/i), "testing1234")
    await user.click(screen.getByRole("button", { name: /save/i }))

    await waitFor(() => expect(UsersService.createUser).toHaveBeenCalled())
  })

  it("refuses an address that is not an email", async () => {
    const user = userEvent.setup()
    renderPage(<AddUser isOpen onClose={vi.fn()} />)

    await user.type(screen.getByLabelText(/email/i), "not-an-email")
    await user.type(screen.getByLabelText(/^set password/i), "testing1234")
    await user.type(screen.getByLabelText(/confirm password/i), "testing1234")
    await user.click(screen.getByRole("button", { name: /save/i }))

    expect(await screen.findByText(/invalid email/i)).toBeInTheDocument()
    expect(UsersService.createUser).not.toHaveBeenCalled()
  })

  it("refuses a confirmation that does not match", async () => {
    const user = userEvent.setup()
    renderPage(<AddUser isOpen onClose={vi.fn()} />)

    await user.type(screen.getByLabelText(/email/i), "new@example.com")
    await user.type(screen.getByLabelText(/^set password/i), "testing1234")
    await user.type(screen.getByLabelText(/confirm password/i), "different1234")
    await user.click(screen.getByRole("button", { name: /save/i }))

    expect(await screen.findByText(/do not match/i)).toBeInTheDocument()
    expect(UsersService.createUser).not.toHaveBeenCalled()
  })

  it("can be dismissed without creating anything", async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()
    renderPage(<AddUser isOpen onClose={onClose} />)

    await user.click(screen.getByRole("button", { name: /cancel/i }))
    expect(onClose).toHaveBeenCalled()
    expect(UsersService.createUser).not.toHaveBeenCalled()
  })
})

describe("editing a user", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("shows who is being edited", () => {
    renderPage(
      <EditUser user={existingUser as never} isOpen onClose={vi.fn()} />,
    )
    expect(screen.getByText("Ada Lovelace")).toBeInTheDocument()
    expect(screen.getByText("someone@example.com")).toBeInTheDocument()
  })

  it("offers the administrator role, the active flag and renewal", () => {
    renderPage(
      <EditUser user={existingUser as never} isOpen onClose={vi.fn()} />,
    )
    expect(
      screen.getByRole("checkbox", { name: /administrator/i }),
    ).not.toBeChecked()
    expect(screen.getByRole("checkbox", { name: /^active/i })).toBeChecked()
    expect(screen.getByRole("checkbox", { name: /renew/i })).not.toBeChecked()
  })

  it("disables an account", async () => {
    const user = userEvent.setup()
    renderPage(
      <EditUser user={existingUser as never} isOpen onClose={vi.fn()} />,
    )
    await user.click(screen.getByRole("checkbox", { name: /^active/i }))
    await user.click(screen.getByRole("button", { name: /save/i }))
    await waitFor(() => expect(UsersService.updateUser).toHaveBeenCalled())
    const call = (UsersService.updateUser as ReturnType<typeof vi.fn>).mock
      .calls[0][0]
    expect(call.username).toBe("someone@example.com")
    expect(call.requestBody.is_active).toBe(false)
    expect(call.requestBody.password).toBeNull()
  })

  it("renews an account", async () => {
    const user = userEvent.setup()
    renderPage(
      <EditUser user={existingUser as never} isOpen onClose={vi.fn()} />,
    )
    await user.click(screen.getByRole("checkbox", { name: /renew/i }))
    await user.click(screen.getByRole("button", { name: /save/i }))
    await waitFor(() => expect(UsersService.updateUser).toHaveBeenCalled())
    expect(
      (UsersService.updateUser as ReturnType<typeof vi.fn>).mock.calls[0][0]
        .requestBody.renew,
    ).toBe(true)
  })

  it("grants the administrator role", async () => {
    const user = userEvent.setup()
    renderPage(
      <EditUser user={existingUser as never} isOpen onClose={vi.fn()} />,
    )
    await user.click(screen.getByRole("checkbox", { name: /administrator/i }))
    await user.click(screen.getByRole("button", { name: /save/i }))
    await waitFor(() => expect(UsersService.updateUser).toHaveBeenCalled())
    expect(
      (UsersService.updateUser as ReturnType<typeof vi.fn>).mock.calls[0][0]
        .requestBody.roles,
    ).toEqual(["admin", "user"])
  })

  it("can be dismissed without saving", async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()
    renderPage(
      <EditUser user={existingUser as never} isOpen onClose={onClose} />,
    )
    await user.click(screen.getByRole("button", { name: /cancel/i }))
    expect(onClose).toHaveBeenCalled()
    expect(UsersService.updateUser).not.toHaveBeenCalled()
  })
})

describe("confirming a deletion", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("names what is about to be deleted", () => {
    renderPage(
      <DeleteAlert
        type="User"
        id="someone@example.com"
        isOpen
        onClose={vi.fn()}
      />,
    )
    expect(screen.getByText(/delete user/i)).toBeInTheDocument()
  })

  it("warns that the action cannot be undone", () => {
    renderPage(
      <DeleteAlert
        type="User"
        id="someone@example.com"
        isOpen
        onClose={vi.fn()}
      />,
    )
    expect(screen.getByText(/not be able to undo/i)).toBeInTheDocument()
  })

  it("deletes the user when confirmed", async () => {
    renderPage(
      <DeleteAlert
        type="User"
        id="someone@example.com"
        isOpen
        onClose={vi.fn()}
      />,
    )
    fireEvent.click(screen.getByRole("button", { name: /delete/i }))
    await waitFor(() => expect(UsersService.deleteUser).toHaveBeenCalled())
  })

  it("refuses a kind of record it does not know how to delete", async () => {
    renderPage(<DeleteAlert type="Widget" id="w1" isOpen onClose={vi.fn()} />)
    fireEvent.click(screen.getByRole("button", { name: /delete/i }))
    await waitFor(() => expect(UsersService.deleteUser).not.toHaveBeenCalled())
    expect(
      await screen.findByText(/while deleting the widget/i),
    ).toBeInTheDocument()
  })

  it("deletes nothing when cancelled", async () => {
    const onClose = vi.fn()
    renderPage(
      <DeleteAlert
        type="User"
        id="someone@example.com"
        isOpen
        onClose={onClose}
      />,
    )

    fireEvent.click(screen.getByRole("button", { name: /cancel/i }))
    expect(onClose).toHaveBeenCalled()
    expect(UsersService.deleteUser).not.toHaveBeenCalled()
  })
})
