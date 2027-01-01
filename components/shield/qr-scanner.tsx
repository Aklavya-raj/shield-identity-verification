"use client"

import { useEffect, useRef, useState } from "react"
import jsQR from "jsqr"
import { Button } from "@/components/ui/button"
import { addFrame, hasTimedOut, IDLE_MS, missingParts } from "@/lib/shield/qr/frames"
import type { FrameResult, Transfer } from "@/lib/shield/qr/frames"
import { scanTimesToCsv } from "@/lib/shield/qr/scan-times"
import type { ScanTimes } from "@/lib/shield/qr/scan-times"

const MAX_SIDE = 1280

type Source = ScanTimes["source"]
type ScanState =
  | { step: "idle" }
  | { step: "opening"; source: Source }
  | { step: "scanning"; source: Source; transfer: Transfer | null; note: string }
  | { step: "complete"; parts: number; seconds: number }
  | { step: "incomplete"; message: string }
  | { step: "unavailable"; message: string }

const GIVEN_UP: Partial<Record<FrameResult, string>> = {
  conflict: "Two different versions of the same code were read.",
  damaged: "Every code was read, but together they are not what was sent.",
  timed_out: `No new code was read for ${IDLE_MS / 1000} seconds.`,
}
const NOTES: Partial<Record<FrameResult, string>> = {
  not_a_frame: "That is some other QR code.",
  invalid: "A code was refused because its numbers do not fit.",
  other_transfer: "A code from another credential was ignored. Show only one at a time.",
}

function describeMissing(transfer: Transfer | null): string {
  if (!transfer) return "No code was read."
  const missing = missingParts(transfer)
  const count = transfer.parts.length
  return `${count - missing.length} of ${count} codes were read. Missing: ${missing.join(", ")}.`
}

interface Scan {
  transfer: Transfer | null
  clickedAt: number
  readyAt: number | null
  firstCodeAt: number | null
  reads: number
  duplicates: number
  rejected: number
  attempts: number
  decodeMs: number[]
}

interface QrScannerProps {
  /** The text that was put together. It is not verified. */
  onScanned: (text: string) => void
}

/** Reads the wallet's QR codes with the camera, or from a video or pictures. It verifies nothing. */
export default function QrScanner({ onScanned }: QrScannerProps): React.JSX.Element {
  const video = useRef<HTMLVideoElement>(null)
  const file = useRef<HTMLInputElement>(null)
  const scan = useRef<Scan | null>(null)
  const stopSource = useRef<(() => void) | null>(null)
  const [state, setState] = useState<ScanState>({ step: "idle" })
  const [times, setTimes] = useState<ScanTimes[]>([])

  function stop(next: ScanState): void {
    scan.current = null
    stopSource.current?.()
    stopSource.current = null
    setState(next)
  }

  useEffect(
    () => () => {
      scan.current = null
      stopSource.current?.()
    },
    [],
  )

  /** Look for one code in a picture. Returns false once the scan is over. */
  function look(current: Scan, source: Source, picture: CanvasImageSource, width: number, height: number): boolean {
    const scale = Math.min(1, MAX_SIDE / Math.max(width, height))
    const canvas = document.createElement("canvas")
    canvas.width = Math.round(width * scale)
    canvas.height = Math.round(height * scale)
    const context = canvas.getContext("2d", { willReadFrequently: true })
    if (!context) return true
    context.drawImage(picture, 0, 0, canvas.width, canvas.height)
    const pixels = context.getImageData(0, 0, canvas.width, canvas.height)

    const start = performance.now()
    const text = jsQR(pixels.data, canvas.width, canvas.height, { inversionAttempts: "dontInvert" })?.data
    const now = performance.now()
    current.decodeMs.push(now - start)
    current.attempts += 1
    if (!text) {
      if (!current.transfer || !hasTimedOut(current.transfer, now)) return true
      stop({ step: "incomplete", message: `${GIVEN_UP.timed_out} ${describeMissing(current.transfer)}` })
      return false
    }

    const before = current.transfer
    const step = addFrame(before, text, now)
    current.reads += 1
    current.transfer = step.transfer
    if (step.result === "added" || step.result === "complete") current.firstCodeAt ??= now
    if (step.result === "duplicate") current.duplicates += 1
    if (NOTES[step.result]) current.rejected += 1

    const givenUp = GIVEN_UP[step.result]
    if (givenUp) {
      stop({ step: "incomplete", message: `${givenUp} ${describeMissing(before)}` })
      return false
    }
    if (step.result === "complete" && step.text !== undefined && step.transfer && current.readyAt !== null) {
      const parts = step.transfer.parts.length
      const firstCodeAt = current.firstCodeAt ?? now
      const sorted = [...current.decodeMs].sort((a, b) => a - b)
      const measured: ScanTimes = {
        source,
        cameraReadyMs: current.readyAt - current.clickedAt,
        firstCodeMs: firstCodeAt - current.readyAt,
        scanMs: now - firstCodeAt,
        codes: parts,
        attempts: current.attempts,
        duplicates: current.duplicates,
        rejected: current.rejected,
        decodeMedianMs: sorted[Math.floor(sorted.length / 2)],
      }
      setTimes((previous) => [...previous, measured])
      stop({ step: "complete", parts, seconds: (now - current.readyAt) / 1000 })
      onScanned(step.text)
      return false
    }
    if (step.result !== "duplicate") {
      setState({ step: "scanning", source, transfer: step.transfer, note: NOTES[step.result] ?? "" })
    }
    return true
  }

  function begin(source: Source): Scan {
    stop({ step: "opening", source })
    const fresh: Scan = {
      transfer: null, clickedAt: performance.now(), readyAt: null, firstCodeAt: null,
      reads: 0, duplicates: 0, rejected: 0, attempts: 0, decodeMs: [],
    }
    scan.current = fresh
    return fresh
  }

  async function watch(current: Scan, source: Source): Promise<void> {
    const player = video.current
    if (!player) return
    await player.play()
    if (scan.current !== current) return
    current.readyAt = performance.now()
    setState({ step: "scanning", source, transfer: null, note: "" })
    const next = (): void => {
      if (scan.current !== current) return
      if (player.ended) {
        stop({ step: "incomplete", message: `The video ended. ${describeMissing(current.transfer)}` })
        return
      }
      if (player.videoWidth && !look(current, source, player, player.videoWidth, player.videoHeight)) return
      setTimeout(next, 30) // leaves time for the page to respond
    }
    next()
  }

  async function openCamera(): Promise<void> {
    const current = begin("camera")
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } },
      })
      const close = (): void => stream.getTracks().forEach((track) => track.stop())
      if (scan.current !== current || !video.current) return close()
      stopSource.current = close
      video.current.srcObject = stream
      await watch(current, "camera")
    } catch {
      if (scan.current !== current) return
      stop({
        step: "unavailable",
        message: "The camera is not available or not allowed. Use a video or pictures of the codes, or paste the credential below.",
      })
    }
  }

  async function readFiles(files: File[]): Promise<void> {
    if (files.length === 0) return
    const film = files.find((item) => item.type.startsWith("video/"))
    const current = begin(film ? "video" : "pictures")
    try {
      if (film && video.current) {
        const address = URL.createObjectURL(film)
        const player = video.current
        stopSource.current = () => {
          player.pause()
          player.removeAttribute("src")
          URL.revokeObjectURL(address)
        }
        player.srcObject = null
        player.src = address
        await watch(current, "video")
        return
      }
      current.readyAt = performance.now()
      for (const item of files) {
        const picture = await createImageBitmap(item)
        const more = look(current, "pictures", picture, picture.width, picture.height)
        picture.close()
        if (!more) return
      }
      stop({ step: "incomplete", message: describeMissing(current.transfer) })
    } catch {
      if (scan.current === current) stop({ step: "unavailable", message: "This file could not be read." })
    }
  }

  const active = state.step === "opening" || state.step === "scanning"
  const live = active && state.source !== "pictures"
  const transfer = state.step === "scanning" ? state.transfer : null

  return (
    <div role="group" aria-label="Scan QR codes" className="space-y-3 text-sm">
      <p className="font-medium text-slate-200">Scan the wallet&apos;s QR codes</p>
      <video ref={video} playsInline muted className={live ? "w-full max-w-md rounded-md bg-slate-950" : "hidden"} />
      <div className="flex flex-wrap gap-2">
        {active ? (
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => stop({ step: "incomplete", message: `Stopped. ${describeMissing(scan.current?.transfer ?? null)}` })}
          >
            Stop scanning
          </Button>
        ) : (
          <>
            <Button type="button" size="sm" variant="secondary" onClick={() => void openCamera()}>
              Scan with the camera
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={() => file.current?.click()}>
              Use a video or pictures
            </Button>
          </>
        )}
      </div>
      <input
        ref={file}
        type="file"
        multiple
        accept="image/png,image/jpeg,video/*"
        aria-label="QR codes: video or picture files"
        className="hidden"
        onChange={(event) => {
          void readFiles([...(event.target.files ?? [])])
          event.target.value = ""
        }}
      />
      {transfer && (
        <ol aria-hidden className="flex flex-wrap gap-1">
          {transfer.parts.map((part, index) => (
            <li
              key={index}
              className={`w-7 rounded py-0.5 text-center text-xs ${part === null ? "bg-slate-800 text-slate-400" : "bg-sky-500/30 text-sky-100"}`}
            >
              {index + 1}
            </li>
          ))}
        </ol>
      )}
      <div role="status" aria-label="Scan" className="min-h-5">
        {state.step === "opening" && <p>Opening...</p>}
        {state.step === "scanning" && (
          <p>
            {transfer ? `${describeMissing(transfer)} Keep the codes in view.` : "Looking for the first code..."}
            {state.note && <span className="text-amber-300"> {state.note}</span>}
          </p>
        )}
        {state.step === "complete" && (
          <p className="text-sky-300">
            Scan complete: {state.parts} codes in {state.seconds.toFixed(1)} seconds. Nothing is verified yet. Ask the
            holder for proof.
          </p>
        )}
        {state.step === "incomplete" && (
          <p className="text-amber-300">Scan incomplete, so nothing was passed on. {state.message}</p>
        )}
        {state.step === "unavailable" && <p className="text-amber-300">{state.message}</p>}
      </div>
      {times.length > 0 && !active && (
        <p className="text-xs text-slate-400">
          {times.length} {times.length === 1 ? "scan" : "scans"} timed on this page.{" "}
          <a
            className="underline"
            download="qr-scan-times.csv"
            href={`data:text/csv;charset=utf-8,${encodeURIComponent(scanTimesToCsv(times))}`}
          >
            Save the times
          </a>{" "}
          (times only, nothing about the person).
        </p>
      )}
    </div>
  )
}
