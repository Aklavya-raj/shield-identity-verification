import { describe, expect, it } from "vitest"
import { ageOn, hasValidVerhoeffChecksum, maskAadhaar } from "../lib/validation"

describe("hasValidVerhoeffChecksum", () => {
  it("accepts numbers with a correct check digit", () => {
    expect(hasValidVerhoeffChecksum("2363")).toBe(true) // standard published example
    expect(hasValidVerhoeffChecksum("999941057058")).toBe(true) // public test number
  })

  it("rejects every single-digit change", () => {
    const valid = "999941057058"
    for (let i = 0; i < valid.length; i++) {
      for (let digit = 0; digit <= 9; digit++) {
        if (String(digit) === valid[i]) continue
        expect(hasValidVerhoeffChecksum(valid.slice(0, i) + digit + valid.slice(i + 1))).toBe(false)
      }
    }
  })

  it("rejects text", () => {
    expect(hasValidVerhoeffChecksum("")).toBe(false)
    expect(hasValidVerhoeffChecksum("99994105705a")).toBe(false)
  })
})

describe("maskAadhaar", () => {
  it("keeps only the last four digits", () => {
    expect(maskAadhaar("999941057058")).toBe("XXXX XXXX 7058")
  })
})

describe("ageOn", () => {
  const today = new Date(2026, 11, 28)

  it("counts a birthday only once it has arrived", () => {
    expect(ageOn("2008-12-28", today)).toBe(18)
    expect(ageOn("2008-12-29", today)).toBe(17)
    expect(ageOn("2009-01-01", today)).toBe(17)
  })

  it("rejects dates that do not exist", () => {
    expect(ageOn("2005-02-30", today)).toBeNull()
    expect(ageOn("2005-13-01", today)).toBeNull()
    expect(ageOn("28-12-2005", today)).toBeNull()
  })
})
