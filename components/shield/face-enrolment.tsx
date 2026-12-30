import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import FacePhoto from "@/components/shield/face-photo"
import { createShieldClient } from "@/lib/shield/api/client"
import type { FaceStatus, Student } from "@/lib/shield/api/types"

const client = createShieldClient()

interface FaceEnrolmentProps {
  student: Student
  token: string
  busy: boolean
  /** Runs one action and shows its message, or its error. */
  perform: (action: () => Promise<string>) => Promise<void>
}

/** Issuer: save, replace or remove a student's face template. */
export default function FaceEnrolment({ student, token, busy, perform }: FaceEnrolmentProps): React.JSX.Element {
  const [status, setStatus] = useState<FaceStatus | null>(null)
  const [photo, setPhoto] = useState<string | null>(null)
  const [agreed, setAgreed] = useState(false)

  useEffect(() => {
    let current = true
    client.faceStatus(token, student.id).then(
      (result) => {
        if (current) setStatus(result)
      },
      () => {
        if (current) setStatus(null)
      },
    )
    return () => {
      current = false
    }
  }, [token, student.id])

  function enrol(): void {
    if (!photo) return
    void perform(async () => {
      setStatus(await client.enrolFace(token, student.id, photo))
      setPhoto(null)
      setAgreed(false)
      return `Saved an encrypted face template for ${student.reference}. The photo was not kept.`
    })
  }

  function remove(): void {
    void perform(async () => {
      await client.removeFace(token, student.id)
      setStatus({ enrolled: false, enrolled_at: null })
      return `Removed the face template for ${student.reference}.`
    })
  }

  return (
    <div className="mb-6 space-y-3 text-sm">
      <h4 className="font-semibold text-white">Optional face check</h4>
      <p>
        {status === null
          ? "Not known."
          : status.enrolled_at
            ? `Enrolled ${new Date(status.enrolled_at).toLocaleString()}.`
            : "Not enrolled."}{" "}
        <span className="text-slate-400">Use a rendered face, or your own with your agreement.</span>
      </p>
      <FacePhoto label="Photo to enrol" photo={photo} onPhotoChange={setPhoto} />
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={agreed} onChange={(event) => setAgreed(event.target.checked)} />
        The person in the photo agreed to this, or is not a real person
      </label>
      <div className="flex flex-wrap gap-2">
        <Button type="button" size="sm" disabled={busy || !photo || !agreed} onClick={enrol}>
          {status?.enrolled ? "Replace face" : "Enrol face"}
        </Button>
        {status?.enrolled && (
          <Button type="button" size="sm" variant="secondary" disabled={busy} onClick={remove}>
            Remove face
          </Button>
        )}
      </div>
    </div>
  )
}
