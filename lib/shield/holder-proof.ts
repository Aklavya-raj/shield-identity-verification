import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js"
import type { Challenge, HolderProof, SignedCredential } from "./api/types"
import { readFields, type Wallet } from "./wallet"

const FORMAT = "SHIELD-holder-proof-1"
const CONTEXT = new TextEncoder().encode("SHIELD holder proof 1")

/**
 * The exact text the wallet signs, with fields in alphabetical order.
 * backend/services/holder_proof.py builds the same text from its own records.
 */
export async function proofText(challenge: Challenge, credential: SignedCredential): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(credential.payload))
  return JSON.stringify({
    challenge_id: challenge.id,
    credential_id: readFields(credential)?.credential_id,
    credential_sha256: Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join(""),
    format: FORMAT,
    nonce: challenge.nonce,
    purpose: challenge.purpose,
    session_id: challenge.session_id,
    verifier_id: challenge.verifier_id,
  })
}

/** Sign one verifier's request with the wallet's private key. Call only after the holder agrees. */
export async function proveHolder(wallet: Wallet, challenge: Challenge): Promise<HolderProof> {
  if (!wallet.credential) throw new Error("This wallet has no credential to prove")
  const text = await proofText(challenge, wallet.credential)
  const signature = ml_dsa65.sign(new TextEncoder().encode(text), wallet.secretKey, { context: CONTEXT })
  return { challengeId: challenge.id, signature }
}
