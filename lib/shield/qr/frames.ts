import { sha256 } from "@noble/hashes/sha2.js"
import { bytesToHex, utf8ToBytes } from "@noble/hashes/utils.js"
import type { SignedCredential } from "../api/types"

/**
 * A signed credential is too long for one QR code, so it is split over several.
 *
 *   SHIELD1|transfer|number|total|length|digest|data
 *
 * Putting the parts together proves nothing: anyone can make or copy these codes. The digest
 * only finds mistakes in reading. The service checks the signature, and the holder's proof
 * shows who is presenting it.
 */
export const FRAME_DATA = 600
export const MAX_FRAMES = 30
export const MAX_LENGTH = FRAME_DATA * MAX_FRAMES
/** A scan is given up when no new part has been read for this long. */
export const IDLE_MS = 30_000

const FRAME = /^SHIELD1\|([0-9a-f]{16})\|([1-9]\d?)\|([1-9]\d?)\|([1-9]\d{0,4})\|([0-9a-f]{32})\|([\x20-\x7e]{1,600})$/

const digestOf = (text: string): string => bytesToHex(sha256(utf8ToBytes(text))).slice(0, 32)

/** Split a credential into QR texts. Every call starts a new transfer with its own identifier. */
export function toFrames({ payload, signature }: SignedCredential): string[] {
  const text = JSON.stringify({ payload, signature }).replace(
    /[^\x20-\x7e]/g,
    (letter) => `\\u${letter.charCodeAt(0).toString(16).padStart(4, "0")}`,
  )
  if (text.length > MAX_LENGTH) throw new Error("This credential is too long for QR codes.")
  const transfer = bytesToHex(crypto.getRandomValues(new Uint8Array(8)))
  const total = Math.ceil(text.length / FRAME_DATA)
  const digest = digestOf(text)
  return Array.from({ length: total }, (_, index) =>
    ["SHIELD1", transfer, index + 1, total, text.length, digest, text.slice(index * FRAME_DATA, (index + 1) * FRAME_DATA)].join("|"),
  )
}

export interface Transfer {
  id: string
  length: number
  digest: string
  /** One place for each part; null until it has been read. */
  parts: readonly (string | null)[]
  startedAt: number
  lastNewAt: number
}

export type FrameResult =
  | "added"
  | "duplicate"
  | "complete"
  /** Some other QR code. */
  | "not_a_frame"
  /** The numbers or lengths do not fit together. */
  | "invalid"
  /** A part of another transfer. The current one continues. */
  | "other_transfer"
  /** Two different versions of the same part. The scan is given up. */
  | "conflict"
  /** Every part was read, but the whole is not what was sent. The scan is given up. */
  | "damaged"
  /** No new part for too long. The scan is given up. */
  | "timed_out"

export interface Step {
  /** What has been read so far, or null when there is nothing to continue. */
  transfer: Transfer | null
  result: FrameResult
  /** The text that was sent. Only with `complete`. Not verified. */
  text?: string
}

export const hasTimedOut = (transfer: Transfer, now: number): boolean => now - transfer.lastNewAt > IDLE_MS

export const missingParts = (transfer: Transfer): number[] =>
  transfer.parts.flatMap((part, index) => (part === null ? [index + 1] : []))

/** Add one scanned text. Parts may come in any order and more than once. */
export function addFrame(current: Transfer | null, scanned: string, now: number): Step {
  if (current && hasTimedOut(current, now)) return { transfer: null, result: "timed_out" }
  const stay = (result: FrameResult): Step => ({ transfer: current, result })

  if (!scanned.startsWith("SHIELD1|")) return stay("not_a_frame")
  const match = FRAME.exec(scanned)
  if (!match) return stay("invalid")
  const [, id, numberText, totalText, lengthText, digest, data] = match
  const [number, total, length] = [Number(numberText), Number(totalText), Number(lengthText)]
  const expected = number < total ? FRAME_DATA : length - (total - 1) * FRAME_DATA
  if (number > total || total !== Math.ceil(length / FRAME_DATA) || total > MAX_FRAMES || data.length !== expected) {
    return stay("invalid")
  }

  if (current && current.id !== id) return stay("other_transfer")
  if (current && (current.length !== length || current.digest !== digest)) return { transfer: null, result: "conflict" }
  const known = current?.parts[number - 1] ?? null
  if (known !== null) return known === data ? stay("duplicate") : { transfer: null, result: "conflict" }

  const before = current?.parts ?? new Array<string | null>(total).fill(null)
  const parts = before.map((part, index) => (index === number - 1 ? data : part))
  const transfer: Transfer = { id, length, digest, parts, startedAt: current?.startedAt ?? now, lastNewAt: now }
  if (parts.includes(null)) return { transfer, result: "added" }

  const text = parts.join("")
  if (digestOf(text) !== digest) return { transfer: null, result: "damaged" }
  return { transfer, result: "complete", text }
}
