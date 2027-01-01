import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import jsQR from "jsqr"
import { QRCodeSVG } from "qrcode.react"
import { describe, expect, it } from "vitest"
import { addFrame, FRAME_DATA, IDLE_MS, MAX_LENGTH, missingParts, toFrames } from "../lib/shield/qr/frames"
import type { FrameResult, Step, Transfer } from "../lib/shield/qr/frames"
import { parsePresented } from "../lib/shield/wallet"

// As long as a real signed credential.
const CREDENTIAL = {
  payload: JSON.stringify({ holder_public_key: "k".repeat(2604), reference: "DEMO-0001" }),
  signature: Array.from({ length: 4412 }, (_, i) => "ABCDEFGHIJKLMNOP"[(i * 7 + (i >> 4)) % 16]).join(""),
}

function readAll(frames: string[], start: Transfer | null = null, now = 0): { results: FrameResult[]; last: Step } {
  let last: Step = { transfer: start, result: "not_a_frame" }
  const results = frames.map((frame) => {
    last = addFrame(last.transfer, frame, now)
    return last.result
  })
  return { results, last }
}

const change = (frame: string, field: number, value: string): string =>
  frame.split("|").map((part, index) => (index === field ? value : part)).join("|")

/** Draw a code as the wallet does, then read its picture as the scanner does. */
function throughQr(text: string, scale = 4): string | undefined {
  const svg = renderToStaticMarkup(createElement(QRCodeSVG, { value: text, level: "L", marginSize: 4 }))
  const modules = Number(/viewBox="0 0 (\d+)/.exec(svg)?.[1])
  const side = modules * scale
  const pixels = new Uint8ClampedArray(side * side * 4).fill(255)
  const dark = [...svg.matchAll(/<path[^>]* d="([^"]+)"/g)].at(-1)?.[1] ?? ""
  // Runs look like "M8,4h3v1H8z", and a run that reaches the edge like "M8 4h1v1H8z".
  for (const [, x, y, width] of dark.matchAll(/M(\d+)[ ,](\d+) ?h(\d+)v1H\d+z/g)) {
    for (let row = Number(y) * scale; row < (Number(y) + 1) * scale; row++) {
      for (let column = Number(x) * scale; column < (Number(x) + Number(width)) * scale; column++) {
        pixels.fill(0, (row * side + column) * 4, (row * side + column) * 4 + 3)
      }
    }
  }
  return jsQR(pixels, side, side, { inversionAttempts: "dontInvert" })?.data
}

describe("multi-frame QR transport", () => {
  const frames = toFrames(CREDENTIAL)

  it("carries a credential through real QR codes, in any order and with repeats", () => {
    const read = frames.map((frame) => throughQr(frame))
    expect(read).toEqual(frames)
    const shuffled = [...read.slice(5), ...read.slice(0, 5).reverse()] as string[]
    const { results, last } = readAll([shuffled[0], ...shuffled])
    expect(results.filter((r) => r === "duplicate")).toHaveLength(1)
    expect(last.result).toBe("complete")
    expect(parsePresented(last.text ?? "")).toEqual(CREDENTIAL)
  })

  it("keeps text outside ASCII", () => {
    const named = { payload: '{"name":"Zoë 学生 😀"}', signature: "AA" }
    expect(parsePresented(readAll(toFrames(named)).last.text ?? "")).toEqual(named)
  })

  it("says which parts are missing, and gives no text until all are there", () => {
    const { last } = readAll(frames.filter((_, index) => index !== 2 && index !== 7))
    expect(last.result).toBe("added")
    expect(last.text).toBeUndefined()
    expect(missingParts(last.transfer!)).toEqual([3, 8])
  })

  it("does not mix two transfers of the same credential", () => {
    const other = toFrames(CREDENTIAL)
    expect(other[0]).not.toBe(frames[0])
    const mixed = frames.map((frame, index) => (index % 2 ? other[index] : frame))
    const { results, last } = readAll(mixed)
    expect(new Set(results)).toEqual(new Set(["added", "other_transfer"]))
    expect(last.text).toBeUndefined()
    expect(readAll(frames, last.transfer).last.result).toBe("complete")
  })

  it("gives up after a pause without a new part, even if old parts keep coming", () => {
    const nothing: Step = { transfer: null, result: "not_a_frame" }
    const { last } = readAll(frames.slice(0, 3))
    const repeated = addFrame(last.transfer, frames[0], IDLE_MS)
    expect(repeated.result).toBe("duplicate")
    expect(addFrame(repeated.transfer, frames[3], IDLE_MS)).toMatchObject({ result: "added" })
    expect(addFrame(repeated.transfer, frames[3], IDLE_MS + 1)).toEqual({ transfer: null, result: "timed_out" })
    // Each new part starts the wait again, so a slow scan can still finish.
    const slow = frames.reduce<Step>((step, frame, index) => addFrame(step.transfer, frame, index * 20_000), nothing)
    expect(slow.result).toBe("complete")
  })

  it("gives up when one part has two versions, or the whole does not match its digest", () => {
    const altered = frames[1].slice(0, -1) + (frames[1].endsWith("A") ? "B" : "A")
    expect(readAll([frames[0], frames[1], altered]).last).toEqual({ transfer: null, result: "conflict" })
    expect(readAll([frames[0], change(frames[1], 5, "0".repeat(32))]).last.result).toBe("conflict")
    expect(readAll([frames[0], altered, ...frames.slice(2)]).last).toEqual({ transfer: null, result: "damaged" })
  })

  it("refuses numbers and lengths that do not fit, and keeps what it has", () => {
    const { transfer } = readAll([frames[0]]).last
    const total = frames.length
    for (const wrong of [
      change(frames[1], 2, "0"),
      change(frames[1], 2, String(total + 1)),
      change(frames[total - 1], 2, String(total + 1)),
      change(frames[1], 3, String(total + 1)),
      change(frames[1], 3, "99"),
      change(frames[1], 4, "1"),
      change(frames[1], 4, "99999"),
      change(frames[1], 1, "short"),
      `${frames[1]}x`,
      frames[1].slice(0, -1),
      "SHIELD1|",
      `SHIELD1|${"0".repeat(5000)}`,
    ]) {
      expect(addFrame(transfer, wrong, 0), wrong.slice(0, 60)).toEqual({ transfer, result: "invalid" })
    }
    expect(addFrame(transfer, "https://example.org", 0)).toEqual({ transfer, result: "not_a_frame" })
  })

  it("has a largest size", () => {
    expect(() => toFrames({ payload: "x".repeat(MAX_LENGTH), signature: "" })).toThrow("too long")
    expect(Math.max(...frames.map((frame) => frame.length))).toBeLessThanOrEqual(FRAME_DATA + 75)
  })
})
