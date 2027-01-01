"use client"

import { useEffect, useState } from "react"
import { describe, readable, Section } from "@/components/shield/shared"
import { createShieldClient } from "@/lib/shield/api/client"
import type { PolicyInfo } from "@/lib/shield/api/types"

const client = createShieldClient()

/** The rules in use and what Z3 proved about them. Read only. */
export default function PolicyView(): React.JSX.Element {
  const [policy, setPolicy] = useState<PolicyInfo | null>(null)
  const [problem, setProblem] = useState("")

  useEffect(() => {
    client.policy().then(setPolicy, (error: unknown) => setProblem(describe(error)))
  }, [])

  return (
    <div className="space-y-6 text-slate-300">
      <Section title="Policy in use">
        <p className="text-sm mb-4">
          Only this policy can grant, deny or send to review. It is a file on this computer and cannot be changed from
          here: edit the file, then restart the service, which refuses to start unless every rule below is proved.
        </p>
        {problem && (
          <p role="status" className="text-sm text-amber-300">
            Not available: {problem}
          </p>
        )}
        {policy && (
          <>
            <p className="text-sm mb-3">
              Version <span className="font-mono text-cyan-300">{policy.version}</span>, {policy.states} states
            </p>
            <pre className="overflow-x-auto rounded-lg border border-slate-700/50 bg-slate-950/60 p-4 text-xs">{policy.text}</pre>
          </>
        )}
      </Section>
      {policy && (
        <>
          <Section title="Checks">
            <div className="grid gap-6 text-sm md:grid-cols-2">
              <div>
                <h4 className="font-semibold text-white">Required for every grant</h4>
                <ul className="mt-2 space-y-1">{policy.required.map((name) => <li key={name}>{readable(name)}</li>)}</ul>
              </div>
              <div>
                <h4 className="font-semibold text-white">Optional: can stop a grant, never cause one</h4>
                <ul className="mt-2 space-y-1">{policy.optional.map((name) => <li key={name}>{readable(name)}</li>)}</ul>
              </div>
            </div>
          </Section>
          <Section title="What the solver found when the service started">
            <ul className="space-y-1 text-sm">
              {policy.findings.map((finding) => (
                <li key={finding.statement}>
                  <span className={finding.status === "proved" ? "text-emerald-300" : "text-red-300"}>
                    {readable(finding.status)}:
                  </span>{" "}
                  {finding.statement}
                </li>
              ))}
            </ul>
            <p className="mt-4 text-xs text-slate-400">
              This covers the decision rules only, not the code that checks signatures or reads the register.
            </p>
          </Section>
        </>
      )}
    </div>
  )
}
