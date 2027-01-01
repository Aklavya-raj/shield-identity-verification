"use client"

import { useEffect, useState } from "react"
import { Label } from "@/components/ui/label"
import { describe, FIELD_STYLE, readable } from "@/components/shield/shared"
import type { HolderCheck } from "@/components/shield/use-holder-check"
import { createShieldClient } from "@/lib/shield/api/client"
import { strategies } from "@/lib/shield/api/types"
import type { Advice, AdviceQuestion, StaffCard, Strategy } from "@/lib/shield/api/types"

const client = createShieldClient()

const CHECK_NAMES: Record<string, string> = {
  face_match: "Face photo",
  staff_card_check: "University card",
  registered_phone_code: "Code to registered phone",
}

const STRATEGY_NAMES: Record<Strategy, string> = {
  fixed_order: "Fixed order",
  rule_order: "Hand-written rules",
  information_gain: "Information gain",
  gain_per_second: "Information gain per second",
}

// This computer cannot see where a visit comes from, so the demonstration offers examples.
const VISITS: Record<string, { label: string; visit: AdviceQuestion["visit"] }> = {
  unknown: { label: "Not known", visit: {} },
  usual: { label: "Example: usual network and country", visit: { new_network: false, new_country: false } },
  network: { label: "Example: new network", visit: { new_network: true, new_country: false } },
  both: { label: "Example: new network and new country", visit: { new_network: true, new_country: true } },
}

const SELECT_STYLE = `h-9 w-full rounded-md border px-3 text-sm ${FIELD_STYLE}`

const nameOf = (check: string): string => CHECK_NAMES[check] ?? readable(check)

function AdviceResult({ advice }: { advice: Advice }): React.JSX.Element {
  return (
    <div className="mt-4 space-y-3">
      <p>
        <span className="text-slate-400">Permitted by the policy: </span>
        {advice.permitted.length > 0 ? advice.permitted.map(nameOf).join(", ") : "none"}
      </p>
      {advice.unavailable.map((item) => (
        <p key={item.check} className="text-amber-300">
          Not available: {nameOf(item.check)}. {item.reason}
        </p>
      ))}
      {advice.ranking.length > 0 && (
        <div>
          <p className="text-slate-400">Order, by {STRATEGY_NAMES[advice.strategy].toLowerCase()}:</p>
          <ol className="mt-1 list-decimal space-y-1 pl-5">
            {advice.ranking.map((item) => (
              <li key={item.check}>
                <span className="font-semibold">{nameOf(item.check)}</span>
                {item.gain_bits !== null && <span> ({item.gain_bits.toFixed(3)} bits)</span>}
                <span className="block text-xs text-slate-400">{item.reason}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
      <p>
        <span className="font-semibold text-sky-300">
          Suggestion: {advice.recommended ? nameOf(advice.recommended) : "no extra check"}.
        </span>{" "}
        {advice.reason}
      </p>
      <p>
        <span className="text-slate-400">Policy, on the evidence when this was suggested: </span>
        {advice.policy_result_now}. {readable(advice.policy_reason_now)}.
      </p>
    </div>
  )
}

/** Shows which optional checks the policy permits and which one is suggested. Advice only. */
export default function AdvicePanel({ holderCheck }: { holderCheck: HolderCheck }): React.JSX.Element | null {
  const { state, photo, staffCard, setStaffCard } = holderCheck
  const [strategy, setStrategy] = useState<Strategy>("information_gain")
  const [visit, setVisit] = useState("unknown")
  const [advice, setAdvice] = useState<Advice | null>(null)
  const [problem, setProblem] = useState("")

  const pending = state.step === "pending" ? state : null
  const photoTaken = photo !== null

  useEffect(() => {
    if (!pending) return
    let current = true
    client
      .advise(pending.challenge.session_id, pending.credential, {
        strategy,
        visit: VISITS[visit].visit,
        photoTaken,
        staffCard,
      })
      .then((reply) => {
        if (!current) return
        setAdvice(reply)
        setProblem("")
      })
      .catch((error: unknown) => {
        if (!current) return
        setAdvice(null)
        setProblem(describe(error))
      })
    return () => {
      current = false
    }
  }, [pending, strategy, visit, photoTaken, staffCard])

  // After the decision, keep showing the advice that was given for that same session.
  const sessionId =
    pending?.challenge.session_id ?? (state.step === "decided" ? state.decision.session_id : null)
  const shown = advice?.session_id === sessionId ? advice : null
  if (!pending && !shown) return null

  return (
    <section aria-label="Suggested optional check" className="mb-6 rounded-lg border border-slate-700 p-4 text-sm">
      <h4 className="font-semibold text-white">Suggested optional check</h4>
      <p className="mt-1 text-xs text-slate-400">
        Advice only. It comes from simulated visits, and the time people need
        is assumed, not measured. The required checks always apply,
        and only the policy decides.
      </p>
      {pending && (
        <div className="mt-3 grid gap-3 md:grid-cols-3">
          <div className="space-y-1">
            <Label htmlFor="advice-strategy">Put checks in order by</Label>
            <select
              id="advice-strategy"
              className={SELECT_STYLE}
              value={strategy}
              onChange={(event) => setStrategy(event.target.value as Strategy)}
            >
              {strategies.map((name) => (
                <option key={name} value={name}>
                  {STRATEGY_NAMES[name]}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="advice-visit">Visit (simulated)</Label>
            <select
              id="advice-visit"
              className={SELECT_STYLE}
              value={visit}
              onChange={(event) => setVisit(event.target.value)}
            >
              {Object.entries(VISITS).map(([name, { label }]) => (
                <option key={name} value={name}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="staff-card">University card</Label>
            <select
              id="staff-card"
              className={SELECT_STYLE}
              value={staffCard ?? ""}
              onChange={(event) => setStaffCard((event.target.value || null) as StaffCard | null)}
            >
              <option value="">Not checked</option>
              <option value="matches">The person matches the card</option>
              <option value="differs">The person does not match</option>
            </select>
          </div>
        </div>
      )}
      {problem && pending && (
        <p role="status" className="mt-3 text-amber-300">
          No advice: {problem} The policy still decides.
        </p>
      )}
      {shown && <AdviceResult advice={shown} />}
    </section>
  )
}
