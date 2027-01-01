import { describe, expect, it, vi } from "vitest"
import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js"
import { createShieldClient } from "../lib/shield/api/client"
import { proofText, proveHolder } from "../lib/shield/holder-proof"
import { createWallet } from "../lib/shield/wallet"
import { fromHex } from "../lib/pqc"
import example from "./data/holder-proof-example.json"

const CONTEXT = new TextEncoder().encode("SHIELD holder proof 1")
const { challenge, credential } = example

describe("holder proof", () => {
  // backend/tests/test_holder_proof.py checks the same example.
  it("signs exactly the text the service rebuilds", async () => {
    expect(await proofText(challenge, credential)).toBe(example.text)
    const signature = Uint8Array.from(Buffer.from(example.signature, "base64"))
    const text = new TextEncoder().encode(example.text)
    expect(ml_dsa65.verify(signature, text, fromHex(example.public_key), { context: CONTEXT })).toBe(true)
  })

  it("is made with the wallet's own key", async () => {
    const wallet = { ...(await createWallet()), credential }
    const { challengeId, signature } = await proveHolder(wallet, challenge)
    const text = new TextEncoder().encode(example.text)
    expect(challengeId).toBe(challenge.id)
    expect(ml_dsa65.verify(signature, text, wallet.publicKey, { context: CONTEXT })).toBe(true)
    expect(ml_dsa65.verify(signature, text, (await createWallet()).publicKey, { context: CONTEXT })).toBe(false)
  })

  it("needs a credential", async () => {
    await expect(proveHolder(await createWallet(), challenge)).rejects.toThrow("no credential")
  })

  it("sends the reply, or null when there was none, and never the private key", async () => {
    const wallet = { ...(await createWallet()), credential }
    const fetcher = vi.fn<Parameters<typeof fetch>, ReturnType<typeof fetch>>(async () => new Response("{}"))
    const client = createShieldClient(undefined, fetcher)
    const proof = await proveHolder(wallet, challenge)
    for (const reply of [proof, null]) await client.decide(challenge.session_id, credential, reply).catch(() => null)
    const bodies = fetcher.mock.calls.map(([, options]) => String(options?.body))
    expect(JSON.parse(bodies[0])).toEqual({
      credential,
      holder_proof: { challenge_id: challenge.id, signature: Buffer.from(proof.signature).toString("base64") },
      face_photo: null,
      staff_card: null,
    })
    expect(JSON.parse(bodies[1])).toEqual({ credential, holder_proof: null, face_photo: null, staff_card: null })
    expect(bodies.join()).not.toContain(Buffer.from(wallet.secretKey).toString("base64").slice(0, 100))
  })
})
