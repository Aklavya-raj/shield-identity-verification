"use client"

import { useState } from "react"
import type { FormEvent } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { describe, FIELD_STYLE, Section, StateBadge } from "@/components/shield/shared"
import { createShieldClient } from "@/lib/shield/api/client"
import type { CredentialStatus } from "@/lib/shield/api/types"

const client = createShieldClient()

/** What a verifier gets without signing in: the reply is shown in full, nothing is added. */
export default function StatusCheck(): React.JSX.Element {
  const [credentialId, setCredentialId] = useState("")
  const [results, setResults] = useState<CredentialStatus[]>([])
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState("")

  async function check(event: FormEvent): Promise<void> {
    event.preventDefault()
    setBusy(true)
    setProblem("")
    try {
      const status = await client.credentialStatus(credentialId.trim())
      setResults((previous) => [status, ...previous.filter((item) => item.id !== status.id)])
      setCredentialId("")
    } catch (error) {
      setProblem(describe(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Section title="Verifier view">
      <p className="text-sm mb-4">
        Anyone at a checking desk can ask for a credential&apos;s status without signing in. This is the whole reply: no
        name, reference or reason. Each result was true at the time shown, so check again for the current status.
      </p>
      <form onSubmit={(event) => void check(event)} className="flex flex-wrap items-end gap-3">
        <div className="space-y-2 flex-1 min-w-64 max-w-md">
          <Label htmlFor="status-credential">Credential ID</Label>
          <Input
            id="status-credential"
            placeholder="crd_..."
            autoComplete="off"
            value={credentialId}
            onChange={(event) => setCredentialId(event.target.value)}
            className={`${FIELD_STYLE} font-mono`}
          />
        </div>
        <Button type="submit" disabled={busy || !credentialId.trim()}>
          Check status
        </Button>
      </form>
      <p role="status" className="mt-3 text-sm min-h-5 text-red-300">
        {problem}
      </p>
      <ul className="space-y-2">
        {results.map((item) => (
          <li key={item.id} className="flex flex-wrap items-center gap-3 text-sm">
            <StateBadge state={item.state} />
            <span className="font-mono text-xs text-slate-300 break-all">{item.id}</span>
            <span className="text-slate-400">Checked {new Date(item.checked_at).toLocaleTimeString()}</span>
          </li>
        ))}
      </ul>
    </Section>
  )
}
