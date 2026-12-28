import { hmac } from "@noble/hashes/hmac.js"
import { sha3_256 } from "@noble/hashes/sha3.js"
import { bytesToHex } from "@noble/hashes/utils.js"

export async function sha256Hex(input: string | Uint8Array): Promise<string> {
  // Copy into a fresh ArrayBuffer-backed view so it satisfies BufferSource
  // (a Uint8Array may be backed by a SharedArrayBuffer, which subtle.digest rejects).
  const data: Uint8Array<ArrayBuffer> =
    typeof input === "string" ? new TextEncoder().encode(input) : new Uint8Array(input)

  const hashBuffer = await crypto.subtle.digest("SHA-256", data)
  return Array.from(new Uint8Array(hashBuffer))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
}

export function hmacSha3Hex(key: string | Uint8Array, message: string | Uint8Array): string {
  const toBytes = (value: string | Uint8Array): Uint8Array =>
    typeof value === "string" ? new TextEncoder().encode(value) : value
  return bytesToHex(hmac(sha3_256, toBytes(key), toBytes(message)))
}

export function crc32Hex(input: string | Uint8Array): string {
  const table = (function () {
    const t = new Uint32Array(256)
    for (let i = 0; i < 256; i++) {
      let c = i
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
      t[i] = c >>> 0
    }
    return t
  })()

  const bytes = typeof input === "string" ? new TextEncoder().encode(input) : input
  let crc = 0xffffffff
  for (let i = 0; i < bytes.length; i++) {
    crc = (crc >>> 8) ^ table[(crc ^ bytes[i]) & 0xff]
  }
  crc = crc ^ 0xffffffff
  return (crc >>> 0).toString(16).padStart(8, "0")
}

export async function generateCIVHex({ inputHash, biometricHash, timestamp }: { inputHash?: string; biometricHash?: string; timestamp?: string; }): Promise<string> {
  const parts = [inputHash || "", biometricHash || "", timestamp || ""].join("|")
  return sha256Hex(parts)
}

export default {
  sha256Hex,
  hmacSha3Hex,
  crc32Hex,
  generateCIVHex,
}
