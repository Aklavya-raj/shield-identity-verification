import { useCallback, useEffect, useRef, useState } from "react"
import { Button } from "@/components/ui/button"

const MAX_SIDE = 640

/** Shrinks a picture and returns it as base64 JPEG. Drawing it again also drops hidden data such as location. */
function toJpeg(source: CanvasImageSource, width: number, height: number): string {
  const scale = Math.min(1, MAX_SIDE / Math.max(width, height))
  const canvas = document.createElement("canvas")
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  canvas.getContext("2d")?.drawImage(source, 0, 0, canvas.width, canvas.height)
  return canvas.toDataURL("image/jpeg", 0.92).split(",")[1] ?? ""
}

interface FacePhotoProps {
  label: string
  /** Base64 JPEG, or null when there is no photo. */
  photo: string | null
  onPhotoChange: (photo: string | null) => void
}

/** Takes one photo with the camera, or from a file when there is no camera. */
export default function FacePhoto({ label, photo, onPhotoChange }: FacePhotoProps): React.JSX.Element {
  const video = useRef<HTMLVideoElement>(null)
  const file = useRef<HTMLInputElement>(null)
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [problem, setProblem] = useState("")

  useEffect(() => {
    if (stream && video.current) video.current.srcObject = stream
    return () => stream?.getTracks().forEach((track) => track.stop())
  }, [stream])

  const open = useCallback(async (): Promise<void> => {
    setProblem("")
    try {
      setStream(await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } }))
    } catch {
      setProblem("The camera is not available or not allowed. The face check is optional.")
    }
  }, [])

  function take(): void {
    const frame = video.current
    if (!frame?.videoWidth) return
    onPhotoChange(toJpeg(frame, frame.videoWidth, frame.videoHeight))
    setStream(null)
  }

  async function choose(chosen: File | undefined): Promise<void> {
    if (!chosen) return
    setProblem("")
    try {
      const bitmap = await createImageBitmap(chosen)
      onPhotoChange(toJpeg(bitmap, bitmap.width, bitmap.height))
      bitmap.close()
    } catch {
      setProblem("This file is not a picture.")
    }
  }

  return (
    <div role="group" aria-label={label} className="space-y-2 text-sm">
      <p className="font-medium">{label}</p>
      {stream && <video ref={video} autoPlay playsInline muted className="w-48 rounded-md bg-slate-950" />}
      {photo && !stream && (
        // eslint-disable-next-line @next/next/no-img-element -- a photo in memory, not a file to optimise
        <img src={`data:image/jpeg;base64,${photo}`} alt="Photo to compare" className="w-32 rounded-md" />
      )}
      <div className="flex flex-wrap gap-2">
        {stream ? (
          <>
            <Button type="button" size="sm" onClick={take}>
              Take photo
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={() => setStream(null)}>
              Close camera
            </Button>
          </>
        ) : (
          <>
            <Button type="button" size="sm" variant="secondary" onClick={() => void open()}>
              Open camera
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={() => file.current?.click()}>
              Use a picture file
            </Button>
          </>
        )}
        {photo && !stream && (
          <Button type="button" size="sm" variant="secondary" onClick={() => onPhotoChange(null)}>
            Remove photo
          </Button>
        )}
      </div>
      <input
        ref={file}
        type="file"
        accept="image/jpeg,image/png"
        aria-label={`${label}: picture file`}
        className="hidden"
        onChange={(event) => {
          void choose(event.target.files?.[0])
          event.target.value = ""
        }}
      />
      {problem && <p className="text-amber-300">{problem}</p>}
    </div>
  )
}
