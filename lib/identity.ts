import { sha3_512, sha3_256 } from "js-sha3"
import { hmacSha3Hex, sha256Hex } from "./crypto"

// CRC16 CCITT-FALSE
export function crc16Hex(input: string | Uint8Array): string {
  const bytes = typeof input === "string" ? new TextEncoder().encode(input) : input
  let crc = 0xffff
  for (let i = 0; i < bytes.length; i++) {
    crc ^= (bytes[i] << 8)
    for (let j = 0; j < 8; j++) {
      crc = (crc & 0x8000) ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff
    }
  }
  return crc.toString(16).toUpperCase().padStart(4, "0")
}

// Base32 Crockford — human-safe, no ambiguous chars
const BASE32_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
export function base32Encode(bytes: Uint8Array): string {
  let bits = 0
  let value = 0
  let output = ""
  for (let i = 0; i < bytes.length; i++) {
    value = (value << 8) | bytes[i]
    bits += 8
    while (bits >= 5) {
      bits -= 5
      output += BASE32_ALPHABET[(value >>> bits) & 0x1f]
    }
  }
  if (bits > 0) {
    output += BASE32_ALPHABET[(value << (5 - bits)) & 0x1f]
  }
  return output
}

export interface IdentityParams {
  aadhaarProof?: string | null
  dob?: string | null
  gender?: string | null
  embedding?: string | Uint8Array | null
  deviceSalt?: string | null
  issuerSalt?: string | null
  nationalRootKey?: string | null
  masterTimeSalt?: string | null
  epochYear?: number | null
  role?: string | null
  region?: string | null
}

export interface IdentityResult {
  layer1: { aadhaarVerified: boolean }
  layer2: { bioHash: string }
  civ: string
  h1: string
  h2: string
  h3: string
  entropy: string
  crc: string
  gspId: string
}

export async function generateIdentity({ aadhaarProof, dob, gender, embedding, deviceSalt, issuerSalt, nationalRootKey, masterTimeSalt, epochYear, role, region }: IdentityParams): Promise<IdentityResult> {
  const aadhaarVerified = !!aadhaarProof

  const embBytes: Uint8Array = typeof embedding === 'string' ? new TextEncoder().encode(embedding) : embedding || new Uint8Array()
  const deviceBytes = new TextEncoder().encode(deviceSalt || '')
  const issuerBytes = new TextEncoder().encode(issuerSalt || '')
  const bioInput = new Uint8Array([...Array.from(embBytes), ...Array.from(deviceBytes), ...Array.from(issuerBytes)])
  const bioHash = sha3_512.array(bioInput)
  const bioHashHex = Array.from(new Uint8Array(bioHash)).map(b => b.toString(16).padStart(2,'0')).join('')

  const civInput = aadhaarVerified
    ? `${aadhaarProof}|${dob}|${gender}|${bioHashHex}|${issuerSalt}`
    : `|${dob}|${gender}|${bioHashHex}|${issuerSalt}`
  const civ = sha3_512(civInput)

  const rootKey = nationalRootKey || 'demo_national_root_key'
  const h1 = hmacSha3Hex(rootKey, civ)

  const epoch = epochYear || new Date().getUTCFullYear()
  const timeSalt = sha3_256((masterTimeSalt || 'master_salt') + '|' + epoch)
  const h2 = hmacSha3Hex(timeSalt, h1)

  const h3 = sha3_256(h2 + '|' + (role || '') + '|' + (region || ''))

  const h3Bytes = new Uint8Array((h3.match(/.{1,2}/g) ?? []).map(b => parseInt(b, 16)))
  const entropyBytes = h3Bytes.slice(0, 5)
  const entropyEncoded = base32Encode(entropyBytes)
  const crc = crc16Hex(entropyEncoded + '|' + (role || '') + '|' + (region || ''))
  const gspId = `${(role || 'UNK').toUpperCase()}-${(region || 'GEN').toUpperCase()}-${entropyEncoded}-${crc}`

  return {
    layer1: { aadhaarVerified },
    layer2: { bioHash: bioHashHex },
    civ,
    h1,
    h2,
    h3,
    entropy: entropyEncoded,
    crc,
    gspId,
  }
}

export default { generateIdentity, crc16Hex, base32Encode }
