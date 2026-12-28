import { describe, it, expect } from "vitest"
import {
  generateDsaKeyPair,
  signGspId,
  verifyGspId,
  generateKemKeyPair,
  kemEncapsulate,
  kemDecapsulate,
  toHex,
  fromHex,
  formatBytesPreview,
} from "../lib/pqc"
import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js"
import vectors from "./data/ml-dsa-65-nist-vectors.json"

describe("toHex / fromHex", () => {
  it("round-trips arbitrary bytes correctly", () => {
    const original = new Uint8Array([0x00, 0x0f, 0x1a, 0xff, 0xab, 0xcd])
    const hex = toHex(original)
    expect(hex).toBe("000f1affabcd")
    const decoded = fromHex(hex)
    expect(decoded).toEqual(original)
  })

  it("handles empty byte array", () => {
    expect(toHex(new Uint8Array([]))).toBe("")
    expect(fromHex("")).toEqual(new Uint8Array([]))
  })

  it("produces lowercase hex", () => {
    const hex = toHex(new Uint8Array([0xde, 0xad, 0xbe, 0xef]))
    expect(hex).toBe("deadbeef")
    expect(hex).toBe(hex.toLowerCase())
  })
})

describe("formatBytesPreview", () => {
  it("returns full hex for short arrays", () => {
    const bytes = new Uint8Array([0xab, 0xcd])
    expect(formatBytesPreview(bytes)).toBe("abcd")
  })

  it("truncates long arrays with ellipsis and byte count", () => {
    const bytes = new Uint8Array(64).fill(0xaa)
    const preview = formatBytesPreview(bytes)
    expect(preview).toContain("…")
    expect(preview).toContain("64 bytes")
  })
})

describe("ML-DSA-65 Digital Signatures (FIPS 204)", () => {
  describe("generateDsaKeyPair", () => {
    it("produces keys of correct lengths", () => {
      const kp = generateDsaKeyPair()
      expect(kp.publicKey.byteLength).toBe(1952)
      expect(kp.secretKey.byteLength).toBe(4032)
    })

    it("produces different keypairs on each call", () => {
      const kp1 = generateDsaKeyPair()
      const kp2 = generateDsaKeyPair()
      expect(toHex(kp1.publicKey)).not.toBe(toHex(kp2.publicKey))
    })

    it("includes non-empty publicKeyHex", () => {
      const kp = generateDsaKeyPair()
      expect(kp.publicKeyHex.length).toBe(1952 * 2)
    })

    it("masks the secret key in secretKeyPreview", () => {
      const kp = generateDsaKeyPair()
      expect(kp.secretKeyPreview).toContain("REDACTED")
    })
  })

  describe("signGspId", () => {
    it("produces a signature of the correct ML-DSA-65 size", () => {
      const kp = generateDsaKeyPair()
      const result = signGspId("GSP-GEN-A3M9KQ2R-1F4C", kp.secretKey)
      expect(result.signatureBytes).toBe(3309)
      expect(result.signature.byteLength).toBe(3309)
    })

    it("reports correct algorithm metadata", () => {
      const kp = generateDsaKeyPair()
      const result = signGspId("test", kp.secretKey)
      expect(result.algorithm).toBe("ML-DSA-65")
      expect(result.fipsStandard).toBe("FIPS 204")
    })

    it("includes the original message in the result", () => {
      const kp = generateDsaKeyPair()
      const msg = "GSP-GEN-HELLO-TEST"
      const result = signGspId(msg, kp.secretKey)
      expect(result.message).toBe(msg)
    })

    it("produces a valid ISO timestamp", () => {
      const kp = generateDsaKeyPair()
      const result = signGspId("test", kp.secretKey)
      expect(() => new Date(result.timestamp)).not.toThrow()
      expect(new Date(result.timestamp).getFullYear()).toBeGreaterThan(2020)
    })
  })

  describe("verifyGspId — sign → verify round-trip", () => {
    it("verifies a freshly signed message correctly", () => {
      const kp = generateDsaKeyPair()
      const message = "GSP-GEN-A3M9KQ2R-1F4C"
      const { signature } = signGspId(message, kp.secretKey)
      const result = verifyGspId(message, signature, kp.publicKey)
      expect(result.valid).toBe(true)
    })

    it("returns algorithm metadata on success", () => {
      const kp = generateDsaKeyPair()
      const { signature } = signGspId("test", kp.secretKey)
      const result = verifyGspId("test", signature, kp.publicKey)
      expect(result.algorithm).toBe("ML-DSA-65")
      expect(result.fipsStandard).toBe("FIPS 204")
    })

    it("rejects a tampered message", () => {
      const kp = generateDsaKeyPair()
      const original = "GSP-GEN-A3M9KQ2R-1F4C"
      const { signature } = signGspId(original, kp.secretKey)
      const result = verifyGspId(original + "_TAMPERED", signature, kp.publicKey)
      expect(result.valid).toBe(false)
    })

    it("rejects verification with a different keypair's public key", () => {
      const kp1 = generateDsaKeyPair()
      const kp2 = generateDsaKeyPair()
      const { signature } = signGspId("test", kp1.secretKey)
      const result = verifyGspId("test", signature, kp2.publicKey)
      expect(result.valid).toBe(false)
    })

    it("rejects a signature with a single bit flipped", () => {
      const kp = generateDsaKeyPair()
      const { signature } = signGspId("test", kp.secretKey)
      const corruptedSig = new Uint8Array(signature)
      corruptedSig[42] ^= 0x01
      const result = verifyGspId("test", corruptedSig, kp.publicKey)
      expect(result.valid).toBe(false)
    })

    it("handles empty string message", () => {
      const kp = generateDsaKeyPair()
      const { signature } = signGspId("", kp.secretKey)
      const result = verifyGspId("", signature, kp.publicKey)
      expect(result.valid).toBe(true)
    })

    it("handles long hash-like messages (SHA-256 hex strings)", () => {
      const kp = generateDsaKeyPair()
      const hashMsg = "a".repeat(64)
      const { signature } = signGspId(hashMsg, kp.secretKey)
      const result = verifyGspId(hashMsg, signature, kp.publicKey)
      expect(result.valid).toBe(true)
    })
  })
})

describe("ML-KEM-768 Key Encapsulation (FIPS 203)", () => {
  describe("generateKemKeyPair", () => {
    it("produces keys of correct lengths", () => {
      const kp = generateKemKeyPair()
      expect(kp.publicKey.byteLength).toBe(1184)
      expect(kp.secretKey.byteLength).toBe(2400)
    })

    it("produces different keypairs on each call", () => {
      const kp1 = generateKemKeyPair()
      const kp2 = generateKemKeyPair()
      expect(toHex(kp1.publicKey)).not.toBe(toHex(kp2.publicKey))
    })

    it("masks the secret key in secretKeyPreview", () => {
      const kp = generateKemKeyPair()
      expect(kp.secretKeyPreview).toContain("REDACTED")
    })
  })

  describe("kemEncapsulate", () => {
    it("produces ciphertext and sharedSecret of correct sizes", () => {
      const kp = generateKemKeyPair()
      const result = kemEncapsulate(kp.publicKey)
      expect(result.ciphertext.byteLength).toBe(1088)
      expect(result.sharedSecret.byteLength).toBe(32)
      expect(result.ciphertextBytes).toBe(1088)
    })

    it("reports correct algorithm metadata", () => {
      const kp = generateKemKeyPair()
      const result = kemEncapsulate(kp.publicKey)
      expect(result.algorithm).toBe("ML-KEM-768")
      expect(result.fipsStandard).toBe("FIPS 203")
    })

    it("produces different ciphertexts for the same public key each time", () => {
      const kp = generateKemKeyPair()
      const r1 = kemEncapsulate(kp.publicKey)
      const r2 = kemEncapsulate(kp.publicKey)
      expect(r1.ciphertextHex).not.toBe(r2.ciphertextHex)
    })
  })

  describe("kemDecapsulate — encapsulate → decapsulate round-trip", () => {
    it("recovers the exact same shared secret", () => {
      const kp = generateKemKeyPair()
      const encap = kemEncapsulate(kp.publicKey)
      const decap = kemDecapsulate(encap.ciphertext, kp.secretKey, encap.sharedSecret)
      expect(decap.matches).toBe(true)
      expect(decap.sharedSecretHex).toBe(encap.sharedSecretHex)
    })

    it("recovered secret is 32 bytes", () => {
      const kp = generateKemKeyPair()
      const encap = kemEncapsulate(kp.publicKey)
      const decap = kemDecapsulate(encap.ciphertext, kp.secretKey)
      expect(decap.sharedSecret.byteLength).toBe(32)
    })

    it("reports correct algorithm metadata", () => {
      const kp = generateKemKeyPair()
      const encap = kemEncapsulate(kp.publicKey)
      const decap = kemDecapsulate(encap.ciphertext, kp.secretKey)
      expect(decap.algorithm).toBe("ML-KEM-768")
      expect(decap.fipsStandard).toBe("FIPS 203")
    })

    it("decapsulating with wrong secret key produces mismatched secret", () => {
      const kp1 = generateKemKeyPair()
      const kp2 = generateKemKeyPair()
      const encap = kemEncapsulate(kp1.publicKey)
      const decap = kemDecapsulate(encap.ciphertext, kp2.secretKey, encap.sharedSecret)
      expect(decap.matches).toBe(false)
    })

    it("shared secret is not all zeros (sanity check)", () => {
      const kp = generateKemKeyPair()
      const encap = kemEncapsulate(kp.publicKey)
      const decap = kemDecapsulate(encap.ciphertext, kp.secretKey)
      const isAllZeros = Array.from(decap.sharedSecret).every((b) => b === 0)
      expect(isAllZeros).toBe(false)
    })
  })
})

// The same file is run against the Python service in backend/tests/test_official_vectors.py.
describe("NIST ML-DSA-65 vectors", () => {
  it("derives the published public keys", () => {
    expect(vectors.keyGen).toHaveLength(25)
    for (const { seed, pk } of vectors.keyGen) {
      expect(toHex(ml_dsa65.keygen(fromHex(seed)).publicKey).toUpperCase()).toBe(pk)
    }
  })

  it.each(vectors.sigVer)("case $tcId: $reason", ({ pk, message, context, signature, valid }) => {
    const result = ml_dsa65.verify(fromHex(signature), fromHex(message), fromHex(pk), { context: fromHex(context) })
    expect(result).toBe(valid)
  })
})
