import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js"
import { ml_kem768 } from "@noble/post-quantum/ml-kem.js"

export function toHex(bytes: Uint8Array): string {
  return Array.from(bytes)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
}

export function fromHex(hex: string): Uint8Array {
  const clean = hex.replace(/\s+/g, "")
  const bytes = new Uint8Array(clean.length / 2)
  for (let i = 0; i < bytes.length; i++) {
    bytes[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16)
  }
  return bytes
}

// Shows first 8 bytes … last 4 bytes with total length
export function formatBytesPreview(bytes: Uint8Array): string {
  const hex = toHex(bytes)
  if (hex.length <= 32) return hex
  return `${hex.slice(0, 16)}…${hex.slice(-8)} (${bytes.length} bytes)`
}

export interface DsaKeyPair {
  publicKey: Uint8Array
  secretKey: Uint8Array
  publicKeyHex: string
  secretKeyPreview: string
}

export interface DsaSignResult {
  signature: Uint8Array
  signatureHex: string
  signaturePreview: string
  signatureBytes: number
  algorithm: "ML-DSA-65"
  fipsStandard: "FIPS 204"
  message: string
  timestamp: string
}

export interface DsaVerifyResult {
  valid: boolean
  algorithm: "ML-DSA-65"
  fipsStandard: "FIPS 204"
  timestamp: string
}

// In production the secret key would live in an HSM; here we generate fresh each time
export function generateDsaKeyPair(): DsaKeyPair {
  const { publicKey, secretKey } = ml_dsa65.keygen()
  return {
    publicKey,
    secretKey,
    publicKeyHex: toHex(publicKey),
    secretKeyPreview: `${toHex(secretKey).slice(0, 16)}…[REDACTED] (${secretKey.length} bytes)`,
  }
}

export function signGspId(gspId: string, secretKey: Uint8Array): DsaSignResult {
  const msgBytes = new TextEncoder().encode(gspId)
  const signature = ml_dsa65.sign(msgBytes, secretKey)
  return {
    signature,
    signatureHex: toHex(signature),
    signaturePreview: formatBytesPreview(signature),
    signatureBytes: signature.length,
    algorithm: "ML-DSA-65",
    fipsStandard: "FIPS 204",
    message: gspId,
    timestamp: new Date().toISOString(),
  }
}

export function verifyGspId(
  gspId: string,
  signature: Uint8Array,
  publicKey: Uint8Array
): DsaVerifyResult {
  const msgBytes = new TextEncoder().encode(gspId)
  let valid = false
  try {
    valid = ml_dsa65.verify(signature, msgBytes, publicKey)
  } catch {
    valid = false
  }
  return {
    valid,
    algorithm: "ML-DSA-65",
    fipsStandard: "FIPS 204",
    timestamp: new Date().toISOString(),
  }
}

export interface KemKeyPair {
  publicKey: Uint8Array
  secretKey: Uint8Array
  publicKeyHex: string
  secretKeyPreview: string
}

export interface KemEncapResult {
  ciphertext: Uint8Array
  ciphertextHex: string
  ciphertextPreview: string
  ciphertextBytes: number
  sharedSecret: Uint8Array
  sharedSecretHex: string
  algorithm: "ML-KEM-768"
  fipsStandard: "FIPS 203"
  timestamp: string
}

export interface KemDecapResult {
  sharedSecret: Uint8Array
  sharedSecretHex: string
  matches: boolean
  algorithm: "ML-KEM-768"
  fipsStandard: "FIPS 203"
  timestamp: string
}

export function generateKemKeyPair(): KemKeyPair {
  const { publicKey, secretKey } = ml_kem768.keygen()
  return {
    publicKey,
    secretKey,
    publicKeyHex: toHex(publicKey),
    secretKeyPreview: `${toHex(secretKey).slice(0, 16)}…[REDACTED] (${secretKey.length} bytes)`,
  }
}

export function kemEncapsulate(publicKey: Uint8Array): KemEncapResult {
  const { cipherText, sharedSecret } = ml_kem768.encapsulate(publicKey)
  return {
    ciphertext: cipherText,
    ciphertextHex: toHex(cipherText),
    ciphertextPreview: formatBytesPreview(cipherText),
    ciphertextBytes: cipherText.length,
    sharedSecret,
    sharedSecretHex: toHex(sharedSecret),
    algorithm: "ML-KEM-768",
    fipsStandard: "FIPS 203",
    timestamp: new Date().toISOString(),
  }
}

export function kemDecapsulate(
  ciphertext: Uint8Array,
  secretKey: Uint8Array,
  originalSharedSecret?: Uint8Array
): KemDecapResult {
  const sharedSecret = ml_kem768.decapsulate(ciphertext, secretKey)
  const sharedSecretHex = toHex(sharedSecret)
  const matches = originalSharedSecret
    ? toHex(originalSharedSecret) === sharedSecretHex
    : true
  return {
    sharedSecret,
    sharedSecretHex,
    matches,
    algorithm: "ML-KEM-768",
    fipsStandard: "FIPS 203",
    timestamp: new Date().toISOString(),
  }
}

export default {
  generateDsaKeyPair,
  signGspId,
  verifyGspId,
  generateKemKeyPair,
  kemEncapsulate,
  kemDecapsulate,
  toHex,
  fromHex,
  formatBytesPreview,
}
