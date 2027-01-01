"use client"

import { useState } from "react"
import type { FormEvent } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { describe, FIELD_STYLE, readable, Section, StateBadge } from "@/components/shield/shared"
import FacePhoto from "@/components/shield/face-photo"
import AdvicePanel from "@/components/shield/advice-panel"
import QrScanner from "@/components/shield/qr-scanner"
import type { HolderCheck } from "@/components/shield/use-holder-check"
import { createShieldClient } from "@/lib/shield/api/client"
import { parsePresented } from "@/lib/shield/wallet"
import type { CredentialCheck, CredentialStatus, Decision } from "@/lib/shield/api/types"

const client = createShieldClient()

const CHECK_LABELS: Record<string, string> = {
  format: "Written in the expected form",
  trusted_issuer: "Names the trusted issuer",
  issuer_signature: "Issuer's signature is valid",
  in_register: "Matches the register",
  not_revoked: "Not revoked",
  not_expired: "Not expired",
  details_current: "Reference is up to date",
  holder_proof: "Holder proved their key",
  face_match: "Face matches the enrolled one (optional)",
  staff_card_check: "Person matches their university card (optional)",
  registered_phone_code: "Code sent to the registered phone (optional, not built)",
}

const OUTCOMES: Record<NonNullable<Decision["checks"]>[string], { label: string; style: string }> = {
  passed: { label: "Passed", style: "text-emerald-300" },
  failed: { label: "Failed", style: "text-red-300" },
  missing: { label: "Missing", style: "text-amber-300" },
  not_reached: { label: "Not reached", style: "text-slate-500" },
}

const RESULT_STYLES: Record<Decision["result"], string> = {
  GRANT: "text-emerald-300",
  REVIEW: "text-amber-300",
  DENY: "text-red-300",
}

function HolderCheckResult({ holderCheck }: { holderCheck: HolderCheck }): React.JSX.Element | null {
  const { state } = holderCheck
  switch (state.step) {
    case "idle":
      return null
    case "working":
      return <p>Working...</p>
    case "pending":
      return (
        <div>
          <p className="font-semibold text-amber-300">Pending: waiting for the wallet to reply.</p>
          <p className="text-slate-400">The student approves this on the Wallet screen.</p>
          <Button size="sm" variant="secondary" className="mt-2" onClick={() => void holderCheck.decline()}>
            Decide without a reply
          </Button>
        </div>
      )
    case "refused":
      return <p className="font-semibold text-red-300">Reply refused: {state.message}</p>
    case "unavailable":
      return <p className="font-semibold text-red-300">Unavailable, so nothing was decided: {state.message}</p>
    case "decided":
      return (
        <div>
          <p className={`font-semibold ${RESULT_STYLES[state.decision.result]}`}>
            Decision: {state.decision.result}.{" "}
            {state.decision.checks?.holder_proof === "passed" ? "Holder proven. " : "Holder not proven. "}
            <span className="font-normal">{readable(state.decision.reason)}.</span>
          </p>
          <p className="text-xs text-slate-400">
            Decided by policy <span className="font-mono">{state.decision.policy_version}</span>
          </p>
          <ul className="mt-2 space-y-1">
            {Object.entries(CHECK_LABELS).map(([name, label]) => {
              const outcome = OUTCOMES[state.decision.checks?.[name] ?? "missing"]
              return (
                <li key={name} className={outcome.style}>
                  {outcome.label}: {label}
                  {name === "face_match" && state.decision.face_result && `. ${readable(state.decision.face_result)}.`}
                </li>
              )
            })}
          </ul>
          {state.proof && (
            <Button size="sm" variant="secondary" className="mt-3" onClick={() => void holderCheck.repeat()}>
              Send the same reply again
            </Button>
          )}
        </div>
      )
  }
}

interface VerifierViewProps {
  presented: string
  onPresentedChange: (text: string) => void
  holderCheck: HolderCheck
}

/** What a verifier can do without signing in. */
export default function VerifierView({
  presented,
  onPresentedChange,
  holderCheck,
}: VerifierViewProps): React.JSX.Element {
  const [result, setResult] = useState<{ text: string; check: CredentialCheck } | null>(null)
  const [credentialId, setCredentialId] = useState("")
  const [statuses, setStatuses] = useState<CredentialStatus[]>([])
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState("")

  // A result belongs to the exact text that was checked, so hide it once the text changes.
  const check = result?.text === presented ? result.check : null
  const failedAt = check ? check.checks.findIndex((item) => !item.passed) : -1

  async function run(action: () => Promise<void>): Promise<void> {
    setBusy(true)
    setProblem("")
    try {
      await action()
    } catch (error) {
      setProblem(describe(error))
    } finally {
      setBusy(false)
    }
  }

  function checkCredential(event: FormEvent): void {
    event.preventDefault()
    setResult(null)
    const credential = parsePresented(presented)
    if (!credential) {
      setProblem("This is not a signed credential.")
      return
    }
    void run(async () => setResult({ text: presented, check: await client.checkCredential(credential) }))
  }

  function askHolder(): void {
    setProblem("")
    const credential = parsePresented(presented)
    if (!credential) {
      setProblem("This is not a signed credential.")
      return
    }
    void holderCheck.ask(credential)
  }

  function checkStatus(event: FormEvent): void {
    event.preventDefault()
    void run(async () => {
      const status = await client.credentialStatus(credentialId.trim())
      setStatuses((previous) => [status, ...previous.filter((item) => item.id !== status.id)])
      setCredentialId("")
    })
  }

  return (
    <Section title="Verifier view">
      <p className="text-sm mb-4">
        No sign-in needed. The local service checks the ML-DSA-65 signature with the issuer key installed in advance,
        then asks the register. A copied credential passes that check, so ask the holder to prove they have its key.
      </p>
      <div className="mb-6">
        <QrScanner onScanned={onPresentedChange} />
      </div>
      <form onSubmit={checkCredential} className="space-y-3">
        <Label htmlFor="presented-credential">Signed credential, scanned or pasted</Label>
        <textarea
          id="presented-credential"
          rows={5}
          spellCheck={false}
          value={presented}
          onChange={(event) => onPresentedChange(event.target.value)}
          className="w-full rounded-md border p-3 font-mono text-xs bg-slate-800/50 border-slate-700 text-white"
        />
        <div className="flex flex-wrap gap-3">
          <Button type="submit" variant="secondary" disabled={busy || !presented.trim()}>
            Check credential
          </Button>
          <Button
            type="button"
            disabled={!presented.trim() || ["working", "pending"].includes(holderCheck.state.step)}
            onClick={askHolder}
          >
            Ask holder for proof
          </Button>
        </div>
      </form>
      <div className="mt-6">
        <FacePhoto label="Optional: photo of the person here" photo={holderCheck.photo} onPhotoChange={holderCheck.setPhoto} />
        <p className="mt-2 text-xs text-slate-400">
          Add it before the wallet replies. It is compared once and not kept. It cannot tell a person from a picture of
          them, so look at the person too.
        </p>
      </div>
      <p role="status" className="mt-3 text-sm min-h-5 text-red-300">
        {problem}
      </p>
      <div role="status" aria-label="Holder check" className="mb-6 text-sm">
        <HolderCheckResult holderCheck={holderCheck} />
      </div>
      <AdvicePanel holderCheck={holderCheck} />
      {check && (
        <div className="mb-6 text-sm">
          <p className={`font-semibold ${check.valid ? "text-emerald-300" : "text-red-300"}`}>
            {check.valid ? "Credential is valid. Holder not proven." : "Credential refused."}{" "}
            <span className="font-normal text-slate-400">
              Checked {new Date(check.checked_at).toLocaleTimeString()}
            </span>
          </p>
          <ul className="mt-2 space-y-1">
            {check.checks.map((item, index) => (
              <li
                key={item.name}
                className={item.passed ? "text-emerald-300" : index === failedAt ? "text-red-300" : "text-slate-500"}
              >
                {item.passed ? "Passed" : index === failedAt ? "Failed" : "Not reached"}: {CHECK_LABELS[item.name]}
              </li>
            ))}
          </ul>
        </div>
      )}

      <form onSubmit={checkStatus} className="flex flex-wrap items-end gap-3">
        <div className="space-y-2 flex-1 min-w-64 max-w-md">
          <Label htmlFor="status-credential">Or ask for the status of a credential ID</Label>
          <Input
            id="status-credential"
            placeholder="crd_..."
            autoComplete="off"
            value={credentialId}
            onChange={(event) => setCredentialId(event.target.value)}
            className={`${FIELD_STYLE} font-mono`}
          />
        </div>
        <Button type="submit" variant="secondary" disabled={busy || !credentialId.trim()}>
          Check status
        </Button>
      </form>
      <ul className="mt-4 space-y-2">
        {statuses.map((item) => (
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
