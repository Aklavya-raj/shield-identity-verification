import { describe, expect, it } from "vitest"
import { ml_kem768 } from "@noble/post-quantum/ml-kem.js"
import { openSealed, seal, type SealedMessage } from "../lib/shield/key-establishment"
import { fromHex, toHex } from "../lib/pqc"
import vectors from "./data/ml-kem-768-vectors.json"

// The same file is run against the Python library in backend/tests/test_key_establishment.py.
describe("published ML-KEM-768 vectors", () => {
  it("derives NIST's public keys", () => {
    expect(vectors.keyGen).toHaveLength(25)
    for (const { d, z, ek } of vectors.keyGen) {
      expect(toHex(ml_kem768.keygen(fromHex(d + z)).publicKey).toUpperCase()).toBe(ek)
    }
  })

  it("encapsulates as NIST does", () => {
    expect(vectors.encapsulation).toHaveLength(25)
    for (const { ek, m, c, k } of vectors.encapsulation) {
      const { cipherText, sharedSecret } = ml_kem768.encapsulate(fromHex(ek), fromHex(m))
      expect(toHex(cipherText).toUpperCase()).toBe(c)
      expect(toHex(sharedSecret).toUpperCase()).toBe(k)
    }
  })

  it.each(vectors.decapsulation)("decapsulates case $tcId: $reason", ({ dk, c, k }) => {
    expect(toHex(ml_kem768.decapsulate(fromHex(c), fromHex(dk))).toUpperCase()).toBe(k)
  })

  it.each(vectors.publicKeyCheck)("checks public key $tcId: $reason", ({ ek, testPassed }) => {
    const use = (): unknown => ml_kem768.encapsulate(fromHex(ek))
    if (testPassed) expect(use).not.toThrow()
    else expect(use).toThrow()
  })

  it.each(vectors.wycheproof)("Wycheproof case $tcId: $comment", ({ seed, c, K, valid }) => {
    const use = (): string => toHex(ml_kem768.decapsulate(fromHex(c), ml_kem768.keygen(fromHex(seed)).secretKey))
    if (valid) expect(use()).toBe(K)
    else expect(use).toThrow()
  })
})

describe("sealed messages", () => {
  const message = new TextEncoder().encode("DEMO-0001")

  it("opens for the recipient and for nobody else", async () => {
    const recipient = ml_kem768.keygen()
    const sealed = await seal(recipient.publicKey, message)
    expect(await openSealed(recipient.secretKey, sealed)).toEqual(message)
    expect(await openSealed(ml_kem768.keygen().secretKey, sealed)).toBeNull()
  })

  it.each(["kemCiphertext", "nonce", "ciphertext"] as (keyof SealedMessage)[])("refuses a changed %s", async (part) => {
    const recipient = ml_kem768.keygen()
    const sealed = await seal(recipient.publicKey, message)
    const flipped = sealed[part].slice()
    flipped[0] ^= 1
    for (const changed of [flipped, sealed[part].slice(1), new Uint8Array(0)]) {
      expect(await openSealed(recipient.secretKey, { ...sealed, [part]: changed })).toBeNull()
    }
  })

  it("never repeats itself for the same message", async () => {
    const { publicKey } = ml_kem768.keygen()
    const [a, b] = [await seal(publicKey, message), await seal(publicKey, message)]
    expect(a.kemCiphertext).not.toEqual(b.kemCiphertext)
    expect(a.ciphertext).not.toEqual(b.ciphertext)
  })
})
