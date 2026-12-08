/**
 * Tests for the shared interface components.
 *
 * These appear on every screen, so a fault in one of them is visible
 * everywhere at once.
 */
import { screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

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

import Card from "../src/components/Card/Card"
import CardHeader from "../src/components/Card/CardHeader"
import NotFound from "../src/components/Common/NotFound"
import SidebarItems from "../src/components/Common/SidebarItems"
import { renderPage } from "./support/render"

describe("the not found page", () => {
  it("says what went wrong in terms a visitor understands", () => {
    renderPage(<NotFound />)
    expect(screen.getByText("404")).toBeInTheDocument()
    expect(screen.getByText(/page not found/i)).toBeInTheDocument()
  })

  it("offers a way back rather than leaving the visitor stranded", () => {
    renderPage(<NotFound />)
    expect(screen.getByRole("link")).toBeInTheDocument()
  })
})

describe("the card containers", () => {
  it("renders whatever it is given", () => {
    renderPage(<Card>Some content</Card>)
    expect(screen.getByText("Some content")).toBeInTheDocument()
  })

  it("passes attributes through to the element", () => {
    renderPage(<Card data-testid="a-card">Some content</Card>)
    expect(screen.getByTestId("a-card")).toBeInTheDocument()
  })

  it("renders a header the same way", () => {
    renderPage(<CardHeader>A heading</CardHeader>)
    expect(screen.getByText("A heading")).toBeInTheDocument()
  })
})

describe("the sidebar", () => {
  it("lists the main areas of the platform", () => {
    renderPage(<SidebarItems />)
    expect(screen.getByText("Dashboard")).toBeInTheDocument()
    expect(screen.getByText("Access Point Map")).toBeInTheDocument()
    expect(screen.getByText("Emulator")).toBeInTheDocument()
  })

  it("opens the API documentation in a new tab, since it leaves the application", () => {
    renderPage(<SidebarItems />)
    const link = screen.getByText("API Documentation").closest("a")
    expect(link).toHaveAttribute("target", "_blank")
    expect(link).toHaveAttribute("rel", expect.stringContaining("noopener"))
  })

  it("points the API documentation at the deployment's own API, not a fixed address", () => {
    renderPage(<SidebarItems />)
    const link = screen.getByText("API Documentation").closest("a")
    expect(link).toHaveAttribute("href", "http://localhost:8888/docs")
    expect(link?.getAttribute("href")).not.toContain("127.0.0.1")
  })

  it("does not offer the admin area to an ordinary user", () => {
    renderPage(<SidebarItems />)
    expect(screen.queryByText("Admin")).toBeNull()
  })

  it("closes the drawer when an item is chosen on a narrow screen", async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()
    renderPage(<SidebarItems onClose={onClose} />)

    await user.click(screen.getByText("Dashboard"))
    expect(onClose).toHaveBeenCalled()
  })
})

describe("the sidebar and the avatar menu", () => {
  it("does not list user settings in the sidebar, since the avatar menu reaches it", () => {
    renderPage(<SidebarItems />)
    expect(screen.queryByText("User Settings")).toBeNull()
  })
})
