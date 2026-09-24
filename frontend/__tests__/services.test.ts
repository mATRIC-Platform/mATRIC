/**
 * Tests for the generated API client.
 *
 * Most of this file is generated and not worth asserting on, but three calls
 * are hand adjusted to match the backend and would fail silently if the
 * adjustment were lost the next time the client is regenerated: registration,
 * password recovery and password reset.
 */

vi.mock("../src/client/core/request", () => ({
  request: vi.fn(() => Promise.resolve({})),
}))

import type { Mock } from "vitest"

import { request } from "../src/client/core/request"
import { LoginService, UsersService } from "../src/client/services"

const lastCall = () => (request as Mock).mock.calls.at(-1)![1]

describe("registration", () => {
  const form = {
    email: "someone@example.com",
    password: "testing1234",
    first_name: "Ada",
    last_name: "Lovelace",
    country: "United Kingdom",
    phone: "",
    organisation: "University of Bristol",
  }

  it("posts to the endpoint the backend exposes", () => {
    UsersService.registerUser({ requestBody: form })
    expect(lastCall().url).toBe("/api/v1/users/signup")
    expect(lastCall().method).toBe("POST")
  })

  it("sends the address as the username the backend expects", () => {
    UsersService.registerUser({ requestBody: form })
    expect(lastCall().body.username).toBe("someone@example.com")
    expect(lastCall().body.password).toBe("testing1234")
  })

  it("sends the profile fields, with empty optional ones as null", () => {
    UsersService.registerUser({ requestBody: form })
    expect(lastCall().body).toEqual({
      username: "someone@example.com",
      password: "testing1234",
      first_name: "Ada",
      last_name: "Lovelace",
      country: "United Kingdom",
      phone: null,
      organisation: "University of Bristol",
    })
  })
})

describe("password recovery", () => {
  it("posts to the recovery endpoint", () => {
    LoginService.recoverPassword({ email: "someone@example.com" })
    expect(lastCall().url).toBe("/api/v1/users/password-recovery")
  })

  it("sends the address in the body rather than in the path", () => {
    LoginService.recoverPassword({ email: "someone@example.com" })
    expect(lastCall().url).not.toContain("someone@example.com")
    expect(lastCall().body).toEqual({ username: "someone@example.com" })
  })
})

describe("password reset", () => {
  it("posts to the reset endpoint", () => {
    LoginService.resetPassword({
      requestBody: { token: "a-token", new_password: "replacement1234" },
    })
    expect(lastCall().url).toBe("/api/v1/users/reset-password")
  })

  it("sends the token alongside the new password", () => {
    LoginService.resetPassword({
      requestBody: { token: "a-token", new_password: "replacement1234" },
    })
    expect(lastCall().body).toEqual({
      token: "a-token",
      new_password: "replacement1234",
    })
  })
})

describe("authentication", () => {
  it("posts credentials to the token endpoint", () => {
    LoginService.loginAccessToken({
      formData: {
        username: "someone@example.com",
        password: "testing1234",
      } as never,
    })
    expect(lastCall().url).toBe("/api/v1/token")
    expect(lastCall().method).toBe("POST")
  })

  it("reads the current user from the me endpoint", () => {
    UsersService.readUserMe()
    expect(lastCall().url).toBe("/api/v1/users/me")
    expect(lastCall().method).toBe("GET")
  })
})
