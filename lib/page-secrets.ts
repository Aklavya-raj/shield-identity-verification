import { hmacSha3Hex } from "./crypto"

/** Random secrets for one page visit. They stay in memory and are never shown, logged or exported. */
export interface PageSecrets {
  inputKey: Uint8Array
  pipelineKey: Uint8Array
  deviceSalt: string
  issuerSalt: string
  nationalRootKey: string
  masterTimeSalt: string
}

export function createPageSecrets(): PageSecrets {
  const randomBytes = (): Uint8Array => crypto.getRandomValues(new Uint8Array(32))
  const randomHex = (): string => Array.from(randomBytes(), (b) => b.toString(16).padStart(2, "0")).join("")
  return {
    inputKey: randomBytes(),
    pipelineKey: randomBytes(),
    deviceSalt: randomHex(),
    issuerSalt: randomHex(),
    nationalRootKey: randomHex(),
    masterTimeSalt: randomHex(),
  }
}

let current: PageSecrets | null = null

/** The secrets of this page visit, made on first use. A refresh makes new ones. */
export function pageSecrets(): PageSecrets {
  current ??= createPageSecrets()
  return current
}

/**
 * Stands in for the input wherever it is shown or exported. A plain hash of a short
 * number can be reversed by trying every number; this cannot, without the page's key.
 */
export function inputReference(inputType: string, value: string, key: Uint8Array = pageSecrets().inputKey): string {
  return hmacSha3Hex(key, `${inputType}|${value}`)
}
