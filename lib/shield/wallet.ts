// The student's wallet: its own key pair and the signed credential it was given.
// Kept in page memory only, so a refresh empties it.

import { z } from "zod"
import { generateDsaKeyPair } from "../pqc"
import { signedCredentialSchema } from "./api/types"
import type { SignedCredential } from "./api/types"

export interface Wallet {
  publicKey: Uint8Array
  /** Never sent, logged or shown. Phase 4 uses it to prove possession. */
  secretKey: Uint8Array
  /** SHA-256 of the public key, as the register shows it. */
  fingerprint: string
  credential: SignedCredential | null
}

const shownFieldsSchema = z.object({
  credential_id: z.string(),
  version: z.number().int(),
  reference: z.string(),
  issuer_id: z.string(),
  issued_at: z.string(),
  expires_at: z.string(),
})

export type ShownFields = z.infer<typeof shownFieldsSchema>

function parseJson(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

/** Create a wallet with a new ML-DSA-65 key pair. */
export async function createWallet(): Promise<Wallet> {
  const { publicKey, secretKey } = generateDsaKeyPair()
  const digest = await crypto.subtle.digest("SHA-256", new Uint8Array(publicKey))
  const fingerprint = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("")
  return { publicKey, secretKey, fingerprint, credential: null }
}

/** Read the signed fields for display. This does not check the signature. */
export function readFields(credential: SignedCredential): ShownFields | null {
  return shownFieldsSchema.safeParse(parseJson(credential.payload)).data ?? null
}

/** Turn text pasted at the verifier back into a signed credential, or null. */
export function parsePresented(text: string): SignedCredential | null {
  return signedCredentialSchema.safeParse(parseJson(text)).data ?? null
}
