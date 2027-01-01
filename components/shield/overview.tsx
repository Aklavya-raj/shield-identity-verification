"use client"

import { useEffect, useState } from "react"
import { TimingTable } from "@/components/shield/research-view"
import { describe, Section } from "@/components/shield/shared"
import { createShieldClient } from "@/lib/shield/api/client"
import type { Health, PolicyInfo } from "@/lib/shield/api/types"

const client = createShieldClient()

const STEPS = [
  ["Issuer", "Registers a student and signs a credential."],
  ["Wallet", "Keeps the credential and its own secret key, and shows the credential as QR codes."],
  ["Verifier", "Scans the codes, checks the signature and register, and sends a fresh request."],
  ["Wallet", "Signs the request. A copied QR code cannot do this."],
  ["Policy", "Grants, denies or sends to a person for review."],
] as const

const RESULTS = [
  ["GRANT", "text-emerald-300", "Every required check passed, and no optional check failed."],
  ["REVIEW", "text-amber-300", "The holder did not reply, or an optional check failed. A person decides."],
  ["DENY", "text-red-300", "A required check failed."],
] as const

/** What SHIELD is doing now. Every value comes from the service or from saved measurements. */
export default function Overview(): React.JSX.Element {
  const [now, setNow] = useState<{ health: Health; policy: PolicyInfo } | null>(null)
  const [problem, setProblem] = useState("")

  useEffect(() => {
    Promise.all([client.health(), client.policy()]).then(
      ([health, policy]) => setNow({ health, policy }),
      (error: unknown) => setProblem(describe(error)),
    )
  }, [])

  const proved = now?.policy.findings.filter((finding) => finding.status === "proved").length

  return (
    <div className="space-y-6 text-slate-300">
      <Section title="Status on this computer">
        <dl role="status" className="grid gap-4 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-slate-400">Local service</dt>
            <dd className={now?.health.status === "ok" ? "text-emerald-300" : "text-amber-300"}>
              {now ? (now.health.status === "ok" ? "Ready" : "Running, but the register is not ready") : problem ? "Not available" : "Checking..."}
            </dd>
          </div>
          <div>
            <dt className="text-slate-400">Policy rules proved by the solver</dt>
            <dd>{now ? `${proved} of ${now.policy.findings.length}` : problem ? "Not available" : "Checking..."}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Policy version</dt>
            <dd className="break-all font-mono">{now?.policy.version ?? (problem ? "Not available" : "Checking...")}</dd>
          </div>
        </dl>
        {problem && <p className="mt-3 text-sm text-amber-300">{problem}</p>}
      </Section>
      <Section title="How a check works">
        <ol className="list-decimal space-y-2 pl-5 text-sm">
          {STEPS.map(([role, text], index) => (
            <li key={index}>
              <span className="font-semibold text-white">{role}.</span> {text}
            </li>
          ))}
        </ol>
        <dl className="mt-6 grid gap-4 text-sm sm:grid-cols-3">
          {RESULTS.map(([name, style, text]) => (
            <div key={name}>
              <dt className={`font-semibold ${style}`}>{name}</dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
      </Section>
      <Section title="Speed">
        <TimingTable />
      </Section>
      <Section title="Limits">
        <ul className="list-disc space-y-1 pl-5 text-sm">
          <li>An academic prototype with made-up identities. It is not ready for real use.</li>
          <li>Someone who borrows an unlocked wallet can pass.</li>
          <li>All roles run on one computer, and the keys are software keys.</li>
        </ul>
      </Section>
    </div>
  )
}
