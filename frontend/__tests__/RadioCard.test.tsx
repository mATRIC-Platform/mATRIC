import { fireEvent, render, screen } from "@testing-library/react"
import { FaWifi } from "react-icons/fa"

import { RadioCard } from "../src/components/Emulator/RadioCard"

describe("RadioCard", () => {
  it("renders its label", () => {
    render(<RadioCard icon={FaWifi}>WiFi</RadioCard>)
    expect(screen.getByText("WiFi")).toBeInTheDocument()
  })

  it("renders the icon it is given", () => {
    const { container } = render(<RadioCard icon={FaWifi}>WiFi</RadioCard>)
    expect(container.querySelector("svg")).toBeInTheDocument()
  })

  it("renders without an icon", () => {
    const { container } = render(<RadioCard>LiFi</RadioCard>)
    expect(screen.getByText("LiFi")).toBeInTheDocument()
    expect(container.querySelector("svg")).toBeNull()
  })

  it("wraps a radio input so the card behaves as one option of a set", () => {
    const { container } = render(<RadioCard icon={FaWifi}>WiFi</RadioCard>)
    expect(container.querySelector("input[type='radio']")).toBeInTheDocument()
  })

  it("selects the underlying input when the card is clicked", () => {
    const { container } = render(<RadioCard icon={FaWifi}>WiFi</RadioCard>)
    const input = container.querySelector(
      "input[type='radio']",
    ) as HTMLInputElement
    fireEvent.click(input)
    expect(input.checked).toBe(true)
  })
})
