// Checks for identity-style input. Use only made-up values in this prototype.

const VERHOEFF_PRODUCT = [
  [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
  [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
  [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
  [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
  [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
  [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
  [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
  [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
  [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
  [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]

const VERHOEFF_POSITION = [
  [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
  [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
  [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
  [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
  [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
  [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
  [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
  [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]

/** Verhoeff check digit test, which catches any single wrong digit or adjacent swap. */
export function hasValidVerhoeffChecksum(digits: string): boolean {
  if (!/^\d+$/.test(digits)) return false
  return (
    Array.from(digits, Number)
      .reverse()
      .reduce((check, digit, index) => VERHOEFF_PRODUCT[check][VERHOEFF_POSITION[index % 8][digit]], 0) === 0
  )
}

/** Keep only the last four digits, e.g. "XXXX XXXX 7058". */
export function maskAadhaar(digits: string): string {
  return `XXXX XXXX ${digits.slice(-4)}`
}

/**
 * What may leave the input form. Aadhaar, PAN and phone numbers keep only their ending;
 * a date or email address is hidden completely, because any part of it narrows it down.
 */
export function maskInput(inputType: "aadhaar" | "pan" | "dob" | "email" | "phone", value: string): string {
  switch (inputType) {
    case "aadhaar":
      return maskAadhaar(value)
    case "pan":
    case "phone":
      return "X".repeat(8) + value.slice(-2)
    case "dob":
      return "XXXX-XX-XX"
    case "email":
      return "XXXX@XXXX"
  }
}

/** Completed years on `today`, or null if the text is not a real YYYY-MM-DD date. */
export function ageOn(dateOfBirth: string, today: Date): number | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateOfBirth)
  if (!match) return null
  const [year, month, day] = match.slice(1).map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return null

  const hadBirthday =
    today.getMonth() + 1 > month || (today.getMonth() + 1 === month && today.getDate() >= day)
  return today.getFullYear() - year - (hadBirthday ? 0 : 1)
}
