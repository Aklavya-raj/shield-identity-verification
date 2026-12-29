"use client"

import { useState, useCallback, useEffect, useRef } from "react"
import { motion } from "framer-motion"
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
import RegisterPanel from "@/components/shield/register-panel"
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

export default function GSPPage() {
  const [activeTab, setActiveTab] = useState("dashboard")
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

  const tabs = [
    { id: "dashboard", label: "Security Dashboard" },
    { id: "input", label: "Input Validator" },
    { id: "biometric", label: "Biometric Capture" },
    { id: "pipeline", label: "Encryption Pipeline" },
    { id: "id", label: "ID Design" },
    { id: "qr", label: "QR Generator" },
    { id: "audit", label: "Audit Trail" },
    { id: "pqc", label: "⚛ PQC Layer" },
    { id: "register", label: "Identity Register" },
  ]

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

  return (
    <main className="min-h-screen bg-gradient-to-b from-slate-950 via-slate-900 to-slate-950 overflow-hidden">
      {/* Animated background grid */}
      <div className="fixed inset-0 opacity-10 pointer-events-none">
        <div className="absolute inset-0 bg-[linear-gradient(rgba(99,102,241,0.1)_1px,transparent_1px),linear-gradient(90deg,rgba(99,102,241,0.1)_1px,transparent_1px)] bg-[size:50px_50px]" />
      </div>

      {/* Cyberpunk accent lines */}
      <div className="fixed top-0 left-0 w-full h-1 bg-gradient-to-r from-transparent via-cyan-500 to-transparent opacity-50" />
      <div className="fixed bottom-0 right-0 w-1 h-full bg-gradient-to-b from-transparent via-purple-500 to-transparent opacity-30" />

      <div className="relative z-10 max-w-7xl mx-auto px-4 py-8">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="mb-12"
        >
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-5xl font-bold bg-gradient-to-r from-cyan-400 via-blue-400 to-purple-400 bg-clip-text text-transparent mb-2">
                GSP Security Platform
              </h1>
              <p className="text-slate-400 text-lg">Military-grade encryption & biometric verification</p>
            </div>
            <motion.div
              animate={{ rotate: 360 }}
              transition={{ duration: 20, repeat: Number.POSITIVE_INFINITY, ease: "linear" }}
              className="w-16 h-16 rounded-full border-2 border-cyan-500 border-t-transparent"
            />
          </div>
        </motion.div>

        {/* Tab Navigation */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          className="mb-8 flex flex-wrap gap-2 p-4 backdrop-blur-xl bg-white/5 rounded-2xl border border-cyan-500/20"
        >
          {tabs.map((tab, index) => (
            <motion.button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: index * 0.05 }}
              className={`px-4 py-2 rounded-lg font-medium transition-all duration-300 ${
                activeTab === tab.id
                  ? "bg-gradient-to-r from-cyan-500 to-blue-500 text-white shadow-lg shadow-cyan-500/50"
                  : "text-slate-300 hover:text-cyan-400 border border-slate-700 hover:border-cyan-500/50"
              }`}
            >
              {tab.label}
            </motion.button>
          ))}
        </motion.div>

        {/* Content Area */}
        <motion.div
          key={activeTab}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -20 }}
          transition={{ duration: 0.3 }}
        >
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
            <div className="grid grid-cols-2 gap-6">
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
          {activeTab === "register" && (
            <RegisterPanel
              issuerSession={issuerSession}
              onIssuerSessionChange={setIssuerSession}
              wallet={wallet}
              onWalletChange={setWallet}
            />
          )}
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
  )
}
