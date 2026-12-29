"use client"

import { jsPDF } from "jspdf"
import type { AuditLogEntry, GspData, PipelineOutputs, StageOutput } from "@/lib/types"

interface MentorReportProps {
  pipelineOutputs: PipelineOutputs | null
  auditLog: AuditLogEntry[]
  gspData: GspData | null
}

export default function MentorReport({ pipelineOutputs, auditLog, gspData }: MentorReportProps) {
  const buildChecklist = () => {
    const items: { name: string; ok: boolean; simulated?: boolean }[] = []
    const stage = (name: string, output: StageOutput | undefined): void => {
      items.push({ name, ok: !!output?.value, simulated: output?.provenance.source === "simulated" })
    }
    stage("Input hash present", pipelineOutputs?.input)
    stage("CIV derived", pipelineOutputs?.civ)
    stage("HMAC computed", pipelineOutputs?.hmac)
    stage("Checksum computed", pipelineOutputs?.checksum)
    stage("Final output", pipelineOutputs?.output)
    items.push({ name: "Biometric linked", ok: !!gspData?.biometricHash })
    items.push({ name: "Audit entries", ok: (auditLog || []).length > 0 })
    return items
  }

  const downloadPDF = () => {
    const doc = new jsPDF()
    doc.setFontSize(14)
    doc.text("GSP Mentor Checklist", 10, 20)
    const items = buildChecklist()
    doc.setFontSize(11)
    items.forEach((it, i) => {
      doc.text(`${i + 1}. ${it.name} — ${it.simulated ? "SIMULATED" : it.ok ? "OK" : "MISSING"}`, 10, 30 + i * 8)
    })
    doc.save(`gsp-checklist-${Date.now()}.pdf`)
  }

  const downloadJSON = () => {
    const report = { date: new Date().toISOString(), pipelineOutputs, auditLog, gspData }
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" })
    const url = URL.createObjectURL(blob)
    const a = document.createElement("a")
    a.href = url
    a.download = `gsp-report-${Date.now()}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  const items = buildChecklist()

  return (
    <div className="rounded-xl p-6 backdrop-blur-xl bg-gradient-to-r from-slate-900/40 to-slate-900/20 border border-slate-700/40">
      <h3 className="text-lg font-bold text-white mb-4">Mentor Checklist</h3>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
        {items.map((it, i) => (
          <div key={i} className={`p-3 rounded border ${it.simulated ? "border-yellow-500/30 bg-yellow-500/5" : it.ok ? "border-emerald-500/30 bg-emerald-500/5" : "border-red-500/30 bg-red-500/5"}`}>
            <p className="text-sm">{it.name}</p>
            <p className={`text-xs font-semibold ${it.simulated ? "text-yellow-300" : it.ok ? "text-emerald-400" : "text-red-400"}`}>{it.simulated ? "Simulated" : it.ok ? "OK" : "Missing"}</p>
          </div>
        ))}
      </div>
      <div className="flex gap-3">
        <button onClick={downloadPDF} className="px-4 py-2 rounded bg-cyan-500 text-white">Download PDF</button>
        <button onClick={downloadJSON} className="px-4 py-2 rounded bg-emerald-500 text-white">Download JSON</button>
      </div>
    </div>
  )
}
