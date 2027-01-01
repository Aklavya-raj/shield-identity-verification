"use client"

import { useCallback, useEffect, useState } from "react"
import type { FormEvent } from "react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { describe, FIELD_STYLE, readable, Section, StateBadge } from "@/components/shield/shared"
import FaceEnrolment from "@/components/shield/face-enrolment"
import { useHolderCheck } from "@/components/shield/use-holder-check"
import VerifierView from "@/components/shield/verifier-view"
import WalletView from "@/components/shield/wallet-view"
import { createShieldClient, ShieldApiError } from "@/lib/shield/api/client"
import type { Wallet } from "@/lib/shield/wallet"
import { revocationReasons } from "@/lib/shield/api/types"
import type {
  AuditCheck,
  AuditEvent,
  Credential,
  Health,
  IssuerToken,
  RevocationReason,
  SignedCredential,
  Student,
} from "@/lib/shield/api/types"

const client = createShieldClient()
const PAGE_SIZE = 20
const DAY_MS = 86_400_000

/** Which role's screens to show. `all` puts them on one page; null keeps the work but shows nothing. */
export type RegisterScreen = "issuer" | "wallet" | "verifier" | "audit" | "all"

interface RegisterPanelProps {
  screen: RegisterScreen | null
  issuerSession: IssuerToken | null
  onIssuerSessionChange: (session: IssuerToken | null) => void
  wallet: Wallet | null
  onWalletChange: (wallet: Wallet) => void
}

interface RegisterData {
  students: Student[]
  hasMore: boolean
  events: AuditEvent[]
  check: AuditCheck
}

export default function RegisterPanel({
  screen,
  issuerSession,
  onIssuerSessionChange,
  wallet,
  onWalletChange,
}: RegisterPanelProps): React.JSX.Element | null {
  const [health, setHealth] = useState<Health | null>(null)
  const [data, setData] = useState<RegisterData | null>(null)
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<Student | null>(null)
  const [credentials, setCredentials] = useState<Credential[]>([])
  const [password, setPassword] = useState("")
  const [reference, setReference] = useState("")
  const [displayName, setDisplayName] = useState("")
  const [lookup, setLookup] = useState("")
  const [correction, setCorrection] = useState("")
  const [presented, setPresented] = useState("")
  const [validDays, setValidDays] = useState("365")
  const [reason, setReason] = useState<RevocationReason>("left_university")
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ text: string; failed: boolean } | null>(null)

  const holderCheck = useHolderCheck()
  const token = issuerSession?.token

  /** Remove every student detail from the screen and forget the sign-in. */
  const clearIssuerView = useCallback(() => {
    onIssuerSessionChange(null)
    setData(null)
    setSelected(null)
    setCredentials([])
    setPage(0)
    setReference("")
    setDisplayName("")
    setLookup("")
    setCorrection("")
    setMessage(null)
  }, [onIssuerSessionChange])

  const fail = useCallback(
    (error: unknown) => {
      if (error instanceof ShieldApiError) {
        if (error.code === "issuer_sign_in_required") clearIssuerView()
        // Do not leave old records on screen as if they were current.
        if (error.code === "service_unreachable") setHealth(null)
      }
      setMessage({ text: describe(error), failed: true })
    },
    [clearIssuerView],
  )

  const loadHealth = useCallback(
    () =>
      client.health().then((result) => {
        setHealth(result)
        setMessage(null)
      }, fail),
    [fail],
  )

  const fetchRegister = useCallback(async (issuerToken: string, pageNumber: number): Promise<RegisterData> => {
    const [students, events, check] = await Promise.all([
      client.listStudents(issuerToken, { limit: PAGE_SIZE + 1, offset: pageNumber * PAGE_SIZE }),
      client.listAuditEvents(issuerToken, { limit: 10 }),
      client.checkAuditLog(issuerToken),
    ])
    return { students: students.slice(0, PAGE_SIZE), hasMore: students.length > PAGE_SIZE, events, check }
  }, [])

  useEffect(() => {
    void loadHealth()
  }, [loadHealth])

  useEffect(() => {
    if (!issuerSession) return
    const expiresAt = Date.parse(issuerSession.expires_at)
    // Compare with the clock each second: one long timer would run late after the Mac sleeps.
    const timer = setInterval(() => {
      if (Date.now() < expiresAt) return
      clearIssuerView()
      setMessage({ text: "Your sign-in expired and the student records were cleared. Sign in again.", failed: true })
    }, 1000)
    return () => clearInterval(timer)
  }, [issuerSession, clearIssuerView])

  const ready = health?.status === "ok"

  useEffect(() => {
    if (!ready || !token) return
    let current = true // ignore a slow reply for a page that is no longer shown
    fetchRegister(token, page).then(
      (result) => {
        if (current) setData(result)
      },
      (error: unknown) => {
        if (current) fail(error)
      },
    )
    return () => {
      current = false
    }
  }, [ready, token, page, fetchRegister, fail])

  /** Run one action at a time, then reload so the screen shows what was saved. */
  async function perform(action: () => Promise<string>): Promise<void> {
    setBusy(true)
    setMessage(null)
    try {
      const text = await action()
      if (token) setData(await fetchRegister(token, page))
      setMessage({ text, failed: false })
    } catch (error) {
      fail(error)
    } finally {
      setBusy(false)
    }
  }

  function signIn(event: FormEvent): void {
    event.preventDefault()
    void perform(async () => {
      try {
        onIssuerSessionChange(await client.signIn(password))
      } finally {
        setPassword("")
      }
      return "Signed in as issuer."
    })
  }

  async function signOut(issuerToken: string): Promise<void> {
    try {
      await client.signOut(issuerToken)
    } catch {
      // The sign-in expires by itself; forget it here either way.
    }
    clearIssuerView()
  }

  function register(event: FormEvent, issuerToken: string): void {
    event.preventDefault()
    void perform(async () => {
      const student = await client.registerStudent(issuerToken, { reference, displayName })
      setReference("")
      setDisplayName("")
      return `Registered ${student.reference}.`
    })
  }

  async function show(student: Student, issuerToken: string): Promise<void> {
    setCredentials(await client.listCredentials(issuerToken, student.id))
    setSelected(student)
    setCorrection("")
  }

  function open(student: Student, issuerToken: string): void {
    void perform(async () => {
      await show(student, issuerToken)
      return `Showing ${student.reference}.`
    })
  }

  function lookUp(event: FormEvent, issuerToken: string): void {
    event.preventDefault()
    void perform(async () => {
      setSelected(null)
      const [student] = await client.listStudents(issuerToken, { reference: lookup })
      if (!student) throw new ShieldApiError(404, "student_not_found", `No student has the reference ${lookup}.`)
      await show(student, issuerToken)
      return `Found ${student.reference}.`
    })
  }

  function correct(event: FormEvent, student: Student, issuerToken: string): void {
    event.preventDefault()
    void perform(async () => {
      const changed = await client.changeReference(issuerToken, student.id, correction)
      await show(changed, issuerToken)
      const stale = credentials.some((item) => item.state === "active")
      return (
        `Corrected ${student.reference} to ${changed.reference}.` +
        (stale ? " The signed credential still shows the old reference, so revoke it as replaced and issue a new one." : "")
      )
    })
  }

  function issue(student: Student, issuerToken: string): void {
    void perform(async () => {
      const keys = await client.listPublicKeys(issuerToken, student.id)
      // Only the wallet's public key comes here. It is registered the first time it is used.
      const key = wallet
        ? (keys.find((item) => item.fingerprint === wallet.fingerprint) ??
          (await client.registerPublicKey(issuerToken, student.id, wallet.publicKey)))
        : keys.at(-1)
      if (!key) throw new ShieldApiError(0, "wallet_key_missing", "Create a key in the student wallet first.")
      const expiresAt = new Date(Date.now() + Number(validDays) * DAY_MS)
      const credential = await client.issueCredential(issuerToken, student.id, key.id, expiresAt)
      if (wallet) onWalletChange({ ...wallet, credential: await client.credentialDocument(issuerToken, credential.id) })
      setCredentials(await client.listCredentials(issuerToken, student.id))
      return `Issued and signed credential version ${credential.version}${wallet ? ", now in the wallet" : ""}.`
    })
  }

  /** A result belongs to the credential that was shown, so a new one clears it. */
  function changePresented(text: string): void {
    setPresented(text)
    holderCheck.reset()
  }

  function present(credential: SignedCredential): void {
    changePresented(JSON.stringify(credential, null, 2))
  }

  function copyToVerifier(credential: Credential, issuerToken: string): void {
    void perform(async () => {
      present(await client.credentialDocument(issuerToken, credential.id))
      return "Copied the signed credential to the verifier."
    })
  }

  function revoke(credential: Credential, issuerToken: string): void {
    if (!window.confirm("Revoke this credential? This cannot be undone.")) return
    void perform(async () => {
      await client.revokeCredential(issuerToken, credential.id, reason)
      const status = await client.credentialStatus(credential.id)
      setCredentials(await client.listCredentials(issuerToken, credential.student_id))
      return `A fresh query now reports this credential as ${status.state}.`
    })
  }

  const shows = (...screens: RegisterScreen[]): boolean => screen === "all" || (screen !== null && screens.includes(screen))
  const daysAreValid = /^\d+$/.test(validDays) && Number(validDays) >= 1 && Number(validDays) <= 1825

  if (!screen) return null

  return (
    <div className="space-y-6 text-slate-300">
      <Section title="Identity Register">
        <p className="text-sm mb-4">
          Student records saved on this computer by the local SHIELD service. Use made-up details only. The
          issuer, wallet and verifier are separate roles with separate keys, shown in one app for demonstration.
          Signatures and checks here are real. Only the visit examples in the verifier view are simulated.
        </p>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span className={ready ? "text-emerald-300" : "text-amber-300"}>
            {ready
              ? "Service ready"
              : health?.database === "needs_migration"
                ? "Service running, but the register needs the migrate command"
                : "Service not available"}
          </span>
          {ready && !health.issuer_configured && (
            <span className="text-amber-300">No issuer password is set. See the README.</span>
          )}
          <Button size="sm" variant="secondary" onClick={() => void loadHealth()}>
            Check again
          </Button>
          {issuerSession && (
            <>
              <Button size="sm" variant="secondary" onClick={() => void signOut(issuerSession.token)}>
                Sign out
              </Button>
              <span className="text-slate-400">
                Signed in until {new Date(issuerSession.expires_at).toLocaleTimeString()}
              </span>
            </>
          )}
        </div>
        <p role="status" className={`mt-4 text-sm min-h-5 ${message?.failed ? "text-red-300" : "text-emerald-300"}`}>
          {message?.text}
        </p>
      </Section>

      {ready && !token && shows("issuer", "audit") && (
        <Section title="Issuer sign-in">
          <form onSubmit={signIn} className="flex flex-wrap items-end gap-3">
            <div className="space-y-2">
              <Label htmlFor="issuer-password">Issuer password</Label>
              <Input
                id="issuer-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className={FIELD_STYLE}
              />
            </div>
            <Button type="submit" disabled={busy || !password}>
              Sign in
            </Button>
          </form>
        </Section>
      )}

      {ready && token && data && shows("issuer") && (
        <>
          <Section title="Students">
            <form onSubmit={(event) => register(event, token)} className="flex flex-wrap items-end gap-3 mb-6">
              <div className="space-y-2">
                <Label htmlFor="student-reference">Reference</Label>
                <Input
                  id="student-reference"
                  placeholder="DEMO-0005"
                  value={reference}
                  onChange={(event) => setReference(event.target.value.toUpperCase())}
                  className={FIELD_STYLE}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="student-name">Made-up name</Label>
                <Input
                  id="student-name"
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                  className={FIELD_STYLE}
                />
              </div>
              <Button type="submit" disabled={busy || !reference || !displayName.trim()}>
                Register student
              </Button>
            </form>

            <form onSubmit={(event) => lookUp(event, token)} className="flex flex-wrap items-end gap-3 mb-6">
              <div className="space-y-2">
                <Label htmlFor="lookup-reference">Find by exact reference</Label>
                <Input
                  id="lookup-reference"
                  value={lookup}
                  onChange={(event) => setLookup(event.target.value.toUpperCase())}
                  className={FIELD_STYLE}
                />
              </div>
              <Button type="submit" variant="secondary" disabled={busy || !lookup}>
                Look up
              </Button>
            </form>

            {data.students.length === 0 ? (
              <p className="text-sm">No students on this page. Register one above, or run the seed command.</p>
            ) : (
              <ul className="divide-y divide-slate-700/50">
                {data.students.map((student) => (
                  <li key={student.id} className="flex items-center justify-between gap-3 py-2">
                    <span>
                      <span className="font-mono text-cyan-300">{student.reference}</span> {student.display_name}
                    </span>
                    <Button size="sm" variant="secondary" disabled={busy} onClick={() => open(student, token)}>
                      Credentials
                    </Button>
                  </li>
                ))}
              </ul>
            )}
            {(page > 0 || data.hasMore) && (
              <div className="flex gap-3 mt-4">
                <Button size="sm" variant="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>
                  Previous
                </Button>
                <Button size="sm" variant="secondary" disabled={!data.hasMore} onClick={() => setPage(page + 1)}>
                  Next
                </Button>
              </div>
            )}
          </Section>

          {selected && (
            <Section title={`Credentials for ${selected.reference}`}>
              <p className="text-sm mb-4">
                {selected.display_name}, student ID{" "}
                <span className="font-mono text-xs text-slate-400 break-all">{selected.id}</span>
              </p>
              <FaceEnrolment key={selected.id} student={selected} token={token} busy={busy} perform={perform} />
              <form
                onSubmit={(event) => correct(event, selected, token)}
                className="flex flex-wrap items-end gap-3 mb-6"
              >
                <div className="space-y-2">
                  <Label htmlFor="corrected-reference">Corrected reference</Label>
                  <Input
                    id="corrected-reference"
                    value={correction}
                    onChange={(event) => setCorrection(event.target.value.toUpperCase())}
                    className={FIELD_STYLE}
                  />
                </div>
                <Button
                  type="submit"
                  variant="secondary"
                  disabled={busy || !correction || correction === selected.reference}
                >
                  Correct reference
                </Button>
              </form>
              {credentials.length === 0 && <p className="text-sm">No credentials yet.</p>}
              <ul className="space-y-3">
                {credentials.map((credential) => (
                  <li key={credential.id} className="p-4 rounded-lg bg-slate-800/40 border border-slate-700/50">
                    <div className="flex flex-wrap items-center gap-3">
                      <StateBadge state={credential.state} />
                      <span className="text-sm">
                        Version {credential.version}, expires {new Date(credential.expires_at).toLocaleString()}
                        {credential.revocation_reason && `, ${readable(credential.revocation_reason).toLowerCase()}`}
                      </span>
                      {credential.state === "active" && (
                        <span className="flex items-center gap-2">
                          <select
                            aria-label="Reason for revoking"
                            value={reason}
                            onChange={(event) => setReason(event.target.value as RevocationReason)}
                            className="h-8 rounded-md px-2 text-sm bg-slate-800 border border-slate-700"
                          >
                            {revocationReasons.map((item) => (
                              <option key={item} value={item}>
                                {readable(item)}
                              </option>
                            ))}
                          </select>
                          <Button
                            size="sm"
                            variant="destructive"
                            disabled={busy}
                            onClick={() => revoke(credential, token)}
                          >
                            Revoke
                          </Button>
                        </span>
                      )}
                    </div>
                    <p className="mt-2 font-mono text-xs text-slate-400 break-all">{credential.id}</p>
                    {credential.signed ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        className="mt-3"
                        disabled={busy}
                        onClick={() => copyToVerifier(credential, token)}
                      >
                        Copy to verifier
                      </Button>
                    ) : (
                      <p className="mt-2 text-xs text-amber-300">Not signed. Revoke it and issue a replacement.</p>
                    )}
                  </li>
                ))}
              </ul>
              {!credentials.some((item) => item.state === "active") && (
                <div className="flex flex-wrap items-end gap-3 mt-4">
                  <div className="space-y-2">
                    <Label htmlFor="valid-days">Valid for (days, up to 1825)</Label>
                    <Input
                      id="valid-days"
                      inputMode="numeric"
                      value={validDays}
                      onChange={(event) => setValidDays(event.target.value)}
                      className={FIELD_STYLE}
                    />
                  </div>
                  <Button disabled={busy || !daysAreValid} onClick={() => issue(selected, token)}>
                    Issue credential
                  </Button>
                </div>
              )}
            </Section>
          )}
        </>
      )}

      {/* Hidden rather than removed, so that moving between roles does not stop a scan or lose a suggestion. */}
      <div hidden={!shows("wallet")}>
        <WalletView wallet={wallet} onWalletChange={onWalletChange} onPresent={present} holderCheck={holderCheck} />
      </div>
      <div hidden={!shows("verifier")}>
        <VerifierView presented={presented} onPresentedChange={changePresented} holderCheck={holderCheck} />
      </div>

      {ready && token && data && shows("audit") && (
        <Section title="Saved audit log">
          <p className={`text-sm mb-4 ${data.check.valid ? "text-emerald-300" : "text-red-300"}`}>
            {data.check.valid
              ? `The links between all ${data.check.events} events are intact.`
              : `The log was altered at event ${data.check.first_invalid_sequence}.`}
          </p>
          <ol className="space-y-2 text-sm">
            {data.events.map((event) => (
              <li key={event.sequence} className="flex flex-wrap gap-x-3">
                <span className="font-mono text-slate-400">#{event.sequence}</span>
                <span className={event.result === "success" ? "text-white" : "text-red-300"}>
                  {readable(event.action)}
                  {event.reason && ` (${readable(event.reason).toLowerCase()})`}
                </span>
                <span className="text-slate-400">{new Date(event.occurred_at).toLocaleString()}</span>
              </li>
            ))}
          </ol>
        </Section>
      )}
    </div>
  )
}
