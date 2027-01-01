"use client"

import { useEffect, useState } from "react"
import { QRCodeCanvas } from "qrcode.react"
import { Button } from "@/components/ui/button"
import { toFrames } from "@/lib/shield/qr/frames"
import type { SignedCredential } from "@/lib/shield/api/types"

// Fewer than three changes a second, so that the codes do not flash.
const STEP_MS = 350

/** Shows a credential as a loop of QR codes for the verifier's camera. */
export default function QrPresenter({ credential }: { credential: SignedCredential }): React.JSX.Element {
  const [frames, setFrames] = useState<string[] | null>(null)
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(true)
  const [leaveOut, setLeaveOut] = useState(false)
  const total = frames?.length ?? 0

  const step = (from: number, by: number): number => {
    const next = (from + by + total) % total
    return leaveOut && next === total - 1 ? (next + by + total) % total : next
  }

  useEffect(() => {
    if (!frames || !playing) return
    const timer = setInterval(() => {
      const last = leaveOut ? frames.length - 1 : frames.length
      setIndex((current) => (current + 1) % last)
    }, STEP_MS)
    return () => clearInterval(timer)
  }, [frames, playing, leaveOut])

  if (!frames) {
    return (
      <Button
        size="sm"
        variant="secondary"
        onClick={() => {
          setFrames(toFrames(credential))
          setIndex(0)
          setPlaying(true)
        }}
      >
        Show as QR codes
      </Button>
    )
  }

  return (
    <div role="group" aria-label="QR codes" className="w-full max-w-md space-y-3 text-sm">
      <div className="rounded-lg bg-white p-3">
        <QRCodeCanvas
          value={frames[index]}
          size={720}
          level="L"
          marginSize={4}
          className="!h-auto !w-full"
          data-frame={index + 1}
          aria-label={`QR code ${index + 1} of ${total}`}
        />
      </div>
      <p>
        Code {index + 1} of {total}. Keep this screen in front of the verifier&apos;s camera until the scan is complete.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" onClick={() => setPlaying(!playing)}>
          {playing ? "Pause" : "Play"}
        </Button>
        <Button size="sm" variant="secondary" disabled={playing} onClick={() => setIndex(step(index, -1))}>
          Previous
        </Button>
        <Button size="sm" variant="secondary" disabled={playing} onClick={() => setIndex(step(index, 1))}>
          Next
        </Button>
        <Button size="sm" variant="secondary" onClick={() => setFrames(null)}>
          Hide codes
        </Button>
      </div>
      <label className="flex items-center gap-2">
        <input
          type="checkbox"
          checked={leaveOut}
          onChange={(event) => {
            setLeaveOut(event.target.checked)
            setIndex(0)
          }}
        />
        Demonstration: leave out the last code
      </label>
      <p className="text-xs text-slate-400">
        Anyone can photograph these codes. They hold no secret, and a copy is not enough: the verifier also asks this
        wallet to sign a fresh request.
      </p>
    </div>
  )
}
