import { ml_kem768 } from "@noble/post-quantum/ml-kem.js"

/**
 * Key-establishment experiment: ML-KEM-768, then HKDF-SHA-256, then AES-256-GCM.
 * It hides a message from everyone but the recipient. It does not show who sent it.
 * research/key_establishment/channel.py does the same in Python.
 */
export interface SealedMessage {
  kemCiphertext: Uint8Array
  nonce: Uint8Array
  ciphertext: Uint8Array
}

const LABEL = "SHIELD key establishment 1"

// Web Crypto's types need bytes that are not in shared memory.
const own = (bytes: Uint8Array): Uint8Array<ArrayBuffer> => new Uint8Array(bytes)

const join = (...parts: Uint8Array[]): Uint8Array<ArrayBuffer> => own(Uint8Array.from(parts.flatMap((p) => [...p])))

async function messageKey(
  sharedSecret: Uint8Array,
  kemCiphertext: Uint8Array,
  publicKey: Uint8Array,
  usage: "encrypt" | "decrypt",
): Promise<CryptoKey> {
  const exchange = new Uint8Array(await crypto.subtle.digest("SHA-256", join(kemCiphertext, publicKey)))
  const info = join(new TextEncoder().encode(LABEL), exchange)
  const secret = await crypto.subtle.importKey("raw", own(sharedSecret), "HKDF", false, ["deriveKey"])
  return crypto.subtle.deriveKey(
    { name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info },
    secret,
    { name: "AES-GCM", length: 256 },
    false,
    [usage],
  )
}

/** Encrypt for the holder of `publicKey`. Every message gets its own secret and key. */
export async function seal(publicKey: Uint8Array, message: Uint8Array): Promise<SealedMessage> {
  const { cipherText: kemCiphertext, sharedSecret } = ml_kem768.encapsulate(publicKey)
  const key = await messageKey(sharedSecret, kemCiphertext, publicKey, "encrypt")
  const nonce = crypto.getRandomValues(new Uint8Array(12))
  const ciphertext = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, key, own(message)))
  return { kemCiphertext, nonce, ciphertext }
}

/** The message, or null if anything was changed or it was meant for another key. */
export async function openSealed(secretKey: Uint8Array, sealed: SealedMessage): Promise<Uint8Array | null> {
  try {
    const sharedSecret = ml_kem768.decapsulate(sealed.kemCiphertext, secretKey)
    const publicKey = ml_kem768.getPublicKey(secretKey)
    const key = await messageKey(sharedSecret, sealed.kemCiphertext, publicKey, "decrypt")
    const iv = own(sealed.nonce)
    if (iv.length !== 12) return null
    return new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv }, key, own(sealed.ciphertext)))
  } catch {
    return null
  }
}
