import type { ReactNode } from "react"
import { ShieldApiError } from "@/lib/shield/api/client"
import type { Credential } from "@/lib/shield/api/types"

export const FIELD_STYLE = "bg-slate-800/50 border-slate-700 text-white"

const STATE_STYLES: Record<Credential["state"], string> = {
  active: "bg-emerald-500/20 text-emerald-300",
  expired: "bg-amber-500/20 text-amber-300",
  revoked: "bg-red-500/20 text-red-300",
}

export function readable(code: string): string {
  const text = code.replace(/_/g, " ")
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function describe(error: unknown): string {
  if (!(error instanceof ShieldApiError)) return "Something went wrong on this page."
  return [error.message, ...error.fields.map((item) => item.message)].join(" ")
}

export function Section({ title, children }: { title: string; children: ReactNode }): React.JSX.Element {
  return (
    <section className="rounded-xl p-6 bg-slate-900/50 border border-slate-700/50">
      <h3 className="text-xl font-bold text-white mb-4">{title}</h3>
      {children}
    </section>
  )
}

export function StateBadge({ state }: { state: Credential["state"] }): React.JSX.Element {
  return <span className={`px-2 py-1 rounded text-xs font-semibold ${STATE_STYLES[state]}`}>{readable(state)}</span>
}
