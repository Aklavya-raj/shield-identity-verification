"use client"

import { useState, useCallback, useEffect, useRef } from "react"
import { motion, MotionConfig } from "framer-motion"
import SecurityDashboard from "@/components/gsp/security-dashboard"
import InputValidator from "@/components/gsp/input-validator"
import BiometricCapture from "@/components/gsp/biometric-capture"
import EncryptionPipeline from "@/components/gsp/encryption-pipeline"
import QRGenerator from "@/components/gsp/qr-generator"
import SecurityAuditTrail from "@/components/gsp/security-audit-trail"
import MentorReport from "@/components/gsp/mentor-report"
import IDCard from "@/components/gsp/id-card"
import IdentitySlide from "@/components/gsp/identity-slide"
import PqcLayer from "@/components/gsp/pqc-layer"
import Overview from "@/components/shield/overview"
import PolicyView from "@/components/shield/policy-view"
import RegisterPanel from "@/components/shield/register-panel"
import type { RegisterScreen } from "@/components/shield/register-panel"
import ResearchView from "@/components/shield/research-view"
import type { IssuerToken } from "@/lib/shield/api/types"
import type { Wallet } from "@/lib/shield/wallet"
import type {
  AuditLogEntry,
  BiometricData,
  CardDetails,
  GspData,
  NewAuditLog,
  PipelineOutputs,
  StageId,
  StageStatus,
} from "@/lib/types"

const SHIELD_TABS = [
  { id: "overview", label: "Overview" },
  { id: "issuer", label: "Issuer" },
  { id: "wallet", label: "Wallet" },
  { id: "verifier", label: "Verifier" },
  { id: "policy", label: "Policy" },
  { id: "audit-log", label: "Audit log" },
  { id: "research", label: "Research" },
  { id: "register", label: "Identity Register" },
]

const EARLIER_TABS = [
  { id: "dashboard", label: "Session Summary" },
  { id: "input", label: "Input Validator" },
  { id: "biometric", label: "Biometric Capture" },
  { id: "pipeline", label: "Encryption Pipeline" },
  { id: "id", label: "ID Design" },
  { id: "qr", label: "QR Generator" },
  { id: "audit", label: "Audit Trail" },
  { id: "pqc", label: "PQC Layer" },
]

const REGISTER_SCREENS: Record<string, RegisterScreen> = {
  issuer: "issuer",
  wallet: "wallet",
  verifier: "verifier",
  "audit-log": "audit",
  register: "all",
}

export default function ShieldPage() {
  const [activeTab, setActiveTab] = useState("overview")
  const [gspData, setGspData] = useState<GspData | null>(null)
  const [auditLog, setAuditLog] = useState<AuditLogEntry[]>([])
  const [biometricData, setBiometricData] = useState<BiometricData | null>(null)
  const [pipelineOutputs, setPipelineOutputs] = useState<PipelineOutputs | null>(null)
  const [, setStageStatuses] = useState<Partial<Record<StageId, StageStatus>>>({})
  const [highlightStage] = useState<StageId | null>(null)
  // Live card details — updated as user types in Input Validator
  const [cardDetails, setCardDetails] = useState<CardDetails>({})
  // Issuer sign-in for the local register. Kept in memory only, never in browser storage.
  const [issuerSession, setIssuerSession] = useState<IssuerToken | null>(null)
  // The student's wallet. Kept here so that switching tabs does not lose its key.
  const [wallet, setWallet] = useState<Wallet | null>(null)
  // Monotonic counter so log ids stay unique even when several logs share a millisecond
  const logSeq = useRef(0)

  const handleAddLog = useCallback((log: NewAuditLog) => {
    logSeq.current += 1
    const entry: AuditLogEntry = {
      ...log,
      id: logSeq.current,
      timestamp: log.timestamp || new Date().toISOString(),
    }
    setAuditLog((prev) => [entry, ...prev])
  }, [])

  // Must be stable: InputValidator calls this from an effect that depends on it,
  // so a new function each render would cause an infinite update loop.
  const handleCardDetailsChange = useCallback((details: CardDetails) => {
    setCardDetails((prev) => ({ ...prev, ...details }))
  }, [])

  useEffect(() => {
    // expose audit logs to window for quick provenance lookups in inspector (fallback)
    window.__GSP_AUDIT__ = auditLog
  }, [auditLog])

  const tabButton = ({ id, label }: { id: string; label: string }) => (
    <button
      key={id}
      type="button"
      aria-current={activeTab === id ? "page" : undefined}
      onClick={() => setActiveTab(id)}
      className={`rounded-lg px-4 py-2 font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-300 ${
        activeTab === id ? "bg-cyan-700 text-white" : "border border-slate-700 text-slate-300 hover:border-cyan-500/50 hover:text-cyan-300"
      }`}
    >
      {label}
    </button>
  )

  return (
    <MotionConfig reducedMotion="user">
    <main className="min-h-screen bg-gradient-to-b from-slate-950 via-slate-900 to-slate-950">
      <div className="mx-auto max-w-7xl px-4 py-8">
        <header className="mb-8">
          <h1 className="mb-1 text-4xl font-bold text-white">SHIELD</h1>
          <p className="text-slate-400">Layered Identity Verification Framework for Secure Digital Identity Management</p>
        </header>

        <nav aria-label="SHIELD" className="mb-3 flex flex-wrap gap-2">
          {SHIELD_TABS.map(tabButton)}
        </nav>
        <details className="mb-8 text-sm" open={EARLIER_TABS.some((tab) => tab.id === activeTab) || undefined}>
          <summary className="cursor-pointer text-slate-400">Earlier project: GSP Security Platform</summary>
          <nav aria-label="Earlier project" className="mt-3 flex flex-wrap gap-2">
            {EARLIER_TABS.map(tabButton)}
          </nav>
        </details>

        <RegisterPanel
          screen={REGISTER_SCREENS[activeTab] ?? null}
          issuerSession={issuerSession}
          onIssuerSessionChange={setIssuerSession}
          wallet={wallet}
          onWalletChange={setWallet}
        />

        {/* Content Area */}
        <motion.div
          key={activeTab}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -20 }}
          transition={{ duration: 0.3 }}
        >
          {activeTab === "overview" && <Overview />}
          {activeTab === "policy" && <PolicyView />}
          {activeTab === "research" && <ResearchView />}
          {activeTab === "dashboard" && <SecurityDashboard gspData={gspData} auditLog={auditLog} />}
          {activeTab === "input" && (
            <InputValidator
              onDataGenerated={(data) => {
                setGspData(data)
                setCardDetails(data)
                handleAddLog({
                  action: "INPUT_VALIDATION",
                  status: "success",
                  details: `Validated: ${data.inputType}`,
                })
              }}
              onCardDetailsChange={handleCardDetailsChange}
            />
          )}
          {activeTab === "biometric" && (
            <BiometricCapture
              onBiometricProcessed={(bio) => {
                handleAddLog({
                  action: "BIOMETRIC_CAPTURE",
                  status: "success",
                  details: `Captured and hashed biometric data`,
                })
                setBiometricData(bio)
                // attach to gspData if existing
                setGspData((prev) => (prev ? { ...prev, biometricHash: bio.hash } : prev))
              }}
            />
          )}
          {activeTab === "pipeline" && (
            <EncryptionPipeline
              data={gspData}
              onPipelineUpdate={(outputs) => setPipelineOutputs(outputs)}
              auditLog={auditLog}
              highlightStage={highlightStage}
              onStageStatusChange={({ stageId, status, pipelineId }) => {
                setStageStatuses((prev) => ({ ...prev, [stageId]: status }))
                // also add a log entry for status change
                handleAddLog({ action: 'ENCRYPTION_STAGE', status: status, details: `${stageId} ${status}`, pipelineId })
              }}
              onStageComplete={(stage) => {
                handleAddLog({
                  action: stage.action || "ENCRYPTION_STAGE",
                  stageId: stage.stageId,
                  status: stage.status || "success",
                  details: stage.details || `Completed: ${stage.stageId}`,
                  pipelineId: stage.pipelineId,
                  value: stage.value,
                  timestamp: stage.timestamp,
                })
              }}
            />
          )}
          {activeTab === "dashboard" && <div className="mt-6"><MentorReport pipelineOutputs={pipelineOutputs} auditLog={auditLog} gspData={gspData} /></div>}
          {activeTab === "id" && (
            <div className="grid gap-6 lg:grid-cols-2">
              <div>
                <IdentitySlide />
              </div>
              <div>
                <IDCard
                  data={{ ...gspData, ...cardDetails, capturedImage: biometricData?.image }}
                  pipelineOutputs={pipelineOutputs ?? undefined}
                />
              </div>
            </div>
          )}
          {activeTab === "qr" && (
            <QRGenerator
              gspData={gspData}
              onQRGenerated={() => {
                handleAddLog({
                  action: "QR_GENERATION",
                  status: "success",
                  details: "QR code generated (not verified)",
                })
              }}
            />
          )}
          {activeTab === "audit" && <SecurityAuditTrail logs={auditLog} />}
          {activeTab === "pqc" && (
            <PqcLayer
              gspData={{
                gspId: pipelineOutputs?.output?.value,
                inputHash: gspData?.hash,
                simulated: pipelineOutputs?.output?.provenance.source === "simulated",
              }}
              onLog={handleAddLog}
            />
          )}
        </motion.div>
      </div>
    </main>
    </MotionConfig>
  )
}
