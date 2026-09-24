/**
 * Tests for the form validation helpers.
 *
 * These decide what the interface accepts before anything reaches the API, so
 * a fault here either turns away valid users or lets invalid values through to
 * a server error.
 */
import { describe, expect, it } from "vitest"

import {
  confirmPasswordRules,
  emailPattern,
  namePattern,
  passwordRules,
} from "../src/utils"

describe("email validation", () => {
  it.each([
    "someone@example.com",
    "first.last@example.co.uk",
    "user+tag@example.org",
    "USER@EXAMPLE.COM",
    "a@b.io",
  ])("accepts %s", (address) => {
    expect(emailPattern.value.test(address)).toBe(true)
  })

  it.each([
    "not-an-email",
    "missing@domain",
    "@example.com",
    "someone@.com",
    "someone example@test.com",
    "",
  ])("rejects %s", (address) => {
    expect(emailPattern.value.test(address)).toBe(false)
  })

  it("explains itself when it rejects", () => {
    expect(emailPattern.message).toBe("Invalid email address")
  })
})

describe("name validation", () => {
  it("accepts an ordinary name", () => {
    expect(namePattern.value.test("Ada Lovelace")).toBe(true)
  })

  it("accepts accented characters", () => {
    expect(namePattern.value.test("Zoë Müller")).toBe(true)
  })

  it("rejects digits", () => {
    expect(namePattern.value.test("Agent 47")).toBe(false)
  })

  it("rejects a name longer than thirty characters", () => {
    expect(namePattern.value.test("x".repeat(31))).toBe(false)
  })
})

describe("password rules", () => {
  it("requires at least eight characters", () => {
    expect(passwordRules().minLength.value).toBe(8)
  })

  it("explains the minimum length when it is not met", () => {
    expect(passwordRules().minLength.message).toContain("8 characters")
  })

  it("is required by default", () => {
    expect(passwordRules().required).toBeDefined()
  })

  it("can be optional, for forms where a blank field means no change", () => {
    expect(passwordRules(false).required).toBeUndefined()
  })
})

describe("password confirmation", () => {
  it("accepts a matching confirmation", () => {
    const rules = confirmPasswordRules(() => ({ password: "testing1234" }))
    expect(rules.validate("testing1234")).toBe(true)
  })

  it("rejects a confirmation that does not match", () => {
    const rules = confirmPasswordRules(() => ({ password: "testing1234" }))
    expect(rules.validate("something-else")).toBe("The passwords do not match")
  })

  it("compares against the new password on a reset form", () => {
    const rules = confirmPasswordRules(() => ({
      new_password: "replacement1234",
    }))
    expect(rules.validate("replacement1234")).toBe(true)
  })

  it("is required by default", () => {
    expect(confirmPasswordRules(() => ({})).required).toBeDefined()
  })

  it("can be optional", () => {
    expect(confirmPasswordRules(() => ({}), false).required).toBeUndefined()
  })

  it("accepts an optional pair that is left blank", () => {
    const rules = confirmPasswordRules(() => ({ password: "" }), false)
    expect(rules.validate("")).toBe(true)
  })

  it("still refuses a mismatch on an optional pair once something is typed", () => {
    const rules = confirmPasswordRules(
      () => ({ password: "testing1234" }),
      false,
    )
    expect(rules.validate("")).toBe("The passwords do not match")
  })
})
