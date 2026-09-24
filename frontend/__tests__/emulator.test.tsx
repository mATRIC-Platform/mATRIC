/**
 * Tests for the emulator wizard.
 *
 * The wizard collects the shape of a simulated deployment across three steps
 * and submits it as one request. Its value is in refusing to advance while
 * the answers are incomplete, and in sending exactly what was entered.
 */
import { fireEvent, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

vi.mock("../src/client", async () => {
  const actual = await vi.importActual<Record<string, unknown>>("../src/client")
  return {
    ...actual,
    EmulatorService: {
      createEmulator: vi.fn(() =>
        Promise.resolve({
          id: "job-1",
          status: "queued",
          message: "Emulation created",
        }),
      ),
    },
  }
})

import { EmulatorService } from "../src/client"
import Multistep from "../src/components/Emulator"
import { renderPage } from "./support/render"

const completeStepOne = async (user: ReturnType<typeof userEvent.setup>) => {
  await user.selectOptions(screen.getByLabelText(/access point type/i), "WiFi")
  await user.type(screen.getByLabelText(/location/i), "Bristol")
}

describe("the emulator wizard", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("opens on the first step", () => {
    renderPage(<Multistep />)
    expect(screen.getByText(/run emulator/i)).toBeInTheDocument()
  })

  it("cannot go back from the first step", () => {
    renderPage(<Multistep />)
    expect(screen.getByRole("button", { name: /back/i })).toBeDisabled()
  })

  it("refuses to advance until the type and location are given", async () => {
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await user.click(screen.getByRole("button", { name: /next/i }))

    // Still on the first step: the type and location are still being asked for.
    expect(screen.getByLabelText(/access point type/i)).toBeInTheDocument()
    expect(screen.queryByLabelText(/no\. of access points/i)).toBeNull()
  })

  it("refuses to advance from the second step with a count of zero", async () => {
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await completeStepOne(user)
    await user.click(screen.getByRole("button", { name: /next/i }))

    // The value is set with a single change event rather than typed, which
    // keeps the test quick when the repository sits on a mounted drive.
    const accessPoints = await screen.findByLabelText(/no\. of access points/i)
    fireEvent.change(accessPoints, { target: { value: "0" } })
    await user.click(screen.getByRole("button", { name: /next/i }))

    // Still on the second step rather than at the summary.
    expect(screen.getByLabelText(/no\. of access points/i)).toBeInTheDocument()
  })

  it("advances once the first step is complete", async () => {
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await completeStepOne(user)
    await user.click(screen.getByRole("button", { name: /next/i }))

    expect(await screen.findByLabelText(/access points/i)).toBeInTheDocument()
  })

  it("allows returning to an earlier step", async () => {
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await completeStepOne(user)
    await user.click(screen.getByRole("button", { name: /next/i }))
    await user.click(screen.getByRole("button", { name: /back/i }))

    expect(
      await screen.findByLabelText(/access point type/i),
    ).toBeInTheDocument()
  })

  it("keeps the answers already given when stepping back", async () => {
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await completeStepOne(user)
    await user.click(screen.getByRole("button", { name: /next/i }))
    await user.click(screen.getByRole("button", { name: /back/i }))

    expect(await screen.findByDisplayValue("Bristol")).toBeInTheDocument()
  })

  it("submits the answers as one request", async () => {
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await completeStepOne(user)
    await user.click(screen.getByRole("button", { name: /next/i }))
    await user.click(await screen.findByRole("button", { name: /next/i }))
    await user.click(await screen.findByRole("button", { name: /submit/i }))

    await waitFor(() =>
      expect(EmulatorService.createEmulator).toHaveBeenCalled(),
    )
    const body = (EmulatorService.createEmulator as ReturnType<typeof vi.fn>)
      .mock.calls[0][0].requestBody
    expect(body.emulator_type).toBe("WiFi")
    expect(body.location).toBe("Bristol")
  })

  it("returns to the first step after a successful submission", async () => {
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await completeStepOne(user)
    await user.click(screen.getByRole("button", { name: /next/i }))
    await user.click(await screen.findByRole("button", { name: /next/i }))
    await user.click(await screen.findByRole("button", { name: /submit/i }))

    expect(
      await screen.findByLabelText(/access point type/i),
    ).toBeInTheDocument()
  })

  it("reports a submission that fails rather than appearing to succeed", async () => {
    ;(
      EmulatorService.createEmulator as ReturnType<typeof vi.fn>
    ).mockRejectedValue({
      body: { detail: "Emulator host unreachable" },
    })
    const user = userEvent.setup()
    renderPage(<Multistep />)

    await completeStepOne(user)
    await user.click(screen.getByRole("button", { name: /next/i }))
    await user.click(await screen.findByRole("button", { name: /next/i }))
    await user.click(await screen.findByRole("button", { name: /submit/i }))

    expect(
      await screen.findByText(/emulator host unreachable/i),
    ).toBeInTheDocument()
  })
})
