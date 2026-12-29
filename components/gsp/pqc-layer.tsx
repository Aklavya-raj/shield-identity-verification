"use client"

/**
 * components/gsp/pqc-layer.tsx
 *
 * Interactive Post-Quantum Cryptography demonstration panel.
 * Implements ML-DSA-65 (FIPS 204) digital signatures and
 * ML-KEM-768 (FIPS 203) key encapsulation.
 *
 * Color palette inspired by Tenable's Post-Quantum Cipher Analysis dashboard:
 *   Primary teal  : #00b4cc  (teal-400)
 *   Navy secondary: #1e3a5f  (blue-900 / indigo-900)
 *   Info blue     : #4a90d9  (sky-500)
 *   Medium orange : #f59e0b  (amber-500)
 *   High / invalid: #dc2626  (red-600)
 *   Safe / valid  : #16a34a  (green-600)
 */

import { useState, useCallback } from "react"
import { motion, AnimatePresence } from "framer-motion"
import {
  Shield,
  Key,
  CheckCircle2,
  XCircle,
  Lock,
  Unlock,
  RefreshCw,
  Copy,
  ChevronDown,
  ChevronUp,
  AlertTriangle,
  Zap,
  Eye,
  EyeOff,
  BarChart2,
} from "lucide-react"
import {
  generateDsaKeyPair,
  signGspId,
  verifyGspId,
  generateKemKeyPair,
  kemEncapsulate,
  kemDecapsulate,
  toHex,
  type DsaKeyPair,
  type DsaSignResult,
  type DsaVerifyResult,
  type KemKeyPair,
  type KemEncapResult,
  type KemDecapResult,
} from "@/lib/pqc"
import { openSealed, seal } from "@/lib/shield/key-establishment"

// ─── Types ────────────────────────────────────────────────────────────────────

interface PqcLayerProps {
  gspData?: { gspId?: string; inputHash?: string; simulated?: boolean } | null
  onLog?: (log: {
    action: string
    status: string
    details: string
  }) => void
}

// ─── Tenable-style palette tokens ─────────────────────────────────────────────
// primary teal   → teal-400  (#2dd4bf) / teal-500 (#14b8a6)
// navy           → blue-900  (#1e3a8a) / indigo-950
// info blue      → sky-400   (#38bdf8)
// medium orange  → amber-500 (#f59e0b)
// high red       → red-600   (#dc2626)
// valid green    → emerald-500 (#10b981)
// panel bg       → slate-900 / slate-800
// card border    → teal-800/40

// ─── Shared sub-components ────────────────────────────────────────────────────

function InfoBadge({
  label,
  value,
  color = "teal",
}: {
  label: string
  value: string
  color?: "teal" | "navy" | "sky" | "amber" | "red" | "emerald"
}) {
  const colorMap: Record<string, string> = {
    teal:    "bg-teal-500/15   text-teal-300   border-teal-500/35",
    navy:    "bg-blue-900/50   text-sky-300    border-blue-700/50",
    sky:     "bg-sky-500/15    text-sky-300    border-sky-500/35",
    amber:   "bg-amber-500/15  text-amber-300  border-amber-500/35",
    red:     "bg-red-600/15    text-red-300    border-red-600/35",
    emerald: "bg-emerald-500/15 text-emerald-300 border-emerald-500/35",
  }
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium border ${colorMap[color]}`}
    >
      <span className="opacity-60">{label}:</span>
      <span>{value}</span>
    </span>
  )
}

function SeverityDot({ level }: { level: "info" | "medium" | "high" | "low" }) {
  const map = {
    info:   "bg-sky-400   border-sky-500",
    low:    "bg-emerald-400 border-emerald-500",
    medium: "bg-amber-400  border-amber-500",
    high:   "bg-red-500    border-red-600",
  }
  return <span className={`inline-block w-2 h-2 rounded-full border ${map[level]}`} />
}

function HashDisplay({
  label,
  value,
  masked = false,
  accent = "teal",
}: {
  label: string
  value: string
  masked?: boolean
  accent?: "teal" | "sky"
}) {
  const [show, setShow] = useState(!masked)
  const textColor = accent === "teal" ? "text-teal-300" : "text-sky-300"
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        <span className="text-xs text-slate-400 font-medium">{label}</span>
        {masked && (
          <button
            onClick={() => setShow((s) => !s)}
            className="text-slate-500 hover:text-teal-400 transition-colors"
            aria-label={show ? "Hide value" : "Show value"}
          >
            {show ? <EyeOff className="w-3 h-3" /> : <Eye className="w-3 h-3" />}
          </button>
        )}
      </div>
      <code
        className={`block w-full text-[11px] font-mono bg-slate-950/60 border border-teal-900/40 rounded-md px-3 py-2 ${textColor} break-all leading-relaxed`}
      >
        {show ? value : "•".repeat(Math.min(value.length, 48)) + "…"}
      </code>
    </div>
  )
}

function CopyButton({ value }: { value: string }) {
  const [copied, setCopied] = useState(false)
  const copy = () => {
    navigator.clipboard.writeText(value)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  return (
    <button
      onClick={copy}
      className="flex items-center gap-1 text-xs text-slate-500 hover:text-teal-400 transition-colors"
    >
      <Copy className="w-3 h-3" />
      {copied ? "Copied!" : "Copy"}
    </button>
  )
}

function SectionCard({
  children,
  className = "",
  accent = "teal",
}: {
  children: React.ReactNode
  className?: string
  accent?: "teal" | "navy"
}) {
  const border =
    accent === "teal"
      ? "border-teal-900/50 bg-teal-950/20"
      : "border-blue-900/50 bg-blue-950/20"
  return (
    <div
      className={`rounded-xl border ${border} backdrop-blur-sm p-5 space-y-4 ${className}`}
    >
      {children}
    </div>
  )
}

// ─── Tenable-style mini bar chart ─────────────────────────────────────────────

function ComparisonBar({
  label,
  value,
  max,
  color,
  note,
}: {
  label: string
  value: number
  max: number
  color: string
  note: string
}) {
  const pct = Math.round((value / max) * 100)
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="font-mono text-slate-300">{label}</span>
        <span className="text-slate-400">{note}</span>
      </div>
      <div className="h-4 w-full bg-slate-800/60 rounded-sm overflow-hidden">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.7, ease: "easeOut" }}
          className={`h-full rounded-sm ${color}`}
        />
      </div>
    </div>
  )
}

// ─── Explainer accordion ──────────────────────────────────────────────────────

function AlgorithmExplainer({
  title,
  items,
}: {
  title: string
  items: { icon: React.ReactNode; text: string; severity?: "info" | "medium" | "high" | "low" }[]
}) {
  const [open, setOpen] = useState(false)
  return (
    <div className="rounded-lg border border-blue-900/40 bg-blue-950/20">
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between px-4 py-3 text-sm text-sky-300 font-medium"
      >
        <span className="flex items-center gap-2">
          <Zap className="w-4 h-4 text-teal-400" />
          {title}
        </span>
        {open ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <ul className="px-4 pb-4 space-y-2">
              {items.map((item, i) => (
                <li key={i} className="flex items-start gap-2 text-xs text-slate-300">
                  <span className="mt-0.5 shrink-0 text-teal-400">{item.icon}</span>
                  <span>
                    {item.severity && (
                      <SeverityDot level={item.severity} />
                    )}{" "}
                    {item.text}
                  </span>
                </li>
              ))}
            </ul>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

// ─── ML-DSA Panel ─────────────────────────────────────────────────────────────

function MlDsaPanel({
  gspId,
  onLog,
}: {
  gspId: string
  onLog?: PqcLayerProps["onLog"]
}) {
  const [keyPair, setKeyPair] = useState<DsaKeyPair | null>(null)
  const [signResult, setSignResult] = useState<DsaSignResult | null>(null)
  const [verifyResult, setVerifyResult] = useState<DsaVerifyResult | null>(null)
  const [tamperMode, setTamperMode] = useState(false)
  const [loading, setLoading] = useState<string | null>(null)

  const handleGenerateKeys = useCallback(() => {
    setLoading("keygen")
    setSignResult(null)
    setVerifyResult(null)
    setTimeout(() => {
      const kp = generateDsaKeyPair()
      setKeyPair(kp)
      setLoading(null)
      onLog?.({
        action: "PQC_DSA_KEYGEN",
        status: "success",
        details: "ML-DSA-65 authority keypair generated (FIPS 204)",
      })
    }, 300)
  }, [onLog])

  const handleSign = useCallback(() => {
    if (!keyPair) return
    setLoading("sign")
    setVerifyResult(null)
    setTimeout(() => {
      const result = signGspId(gspId, keyPair.secretKey)
      setSignResult(result)
      setLoading(null)
      onLog?.({
        action: "PQC_DSA_SIGN",
        status: "success",
        details: `ML-DSA-65 signature created (${result.signatureBytes} bytes)`,
      })
    }, 400)
  }, [keyPair, gspId, onLog])

  const handleVerify = useCallback(() => {
    if (!keyPair || !signResult) return
    setLoading("verify")
    setTimeout(() => {
      const messageToVerify = tamperMode ? gspId + "_TAMPERED" : gspId
      const result = verifyGspId(messageToVerify, signResult.signature, keyPair.publicKey)
      setVerifyResult(result)
      setLoading(null)
      onLog?.({
        action: "PQC_DSA_VERIFY",
        status: result.valid ? "success" : "failure",
        details: `ML-DSA-65 verification: ${result.valid ? "VALID ✓" : "INVALID ✗"}${tamperMode ? " (tampered message)" : ""}`,
      })
    }, 400)
  }, [keyPair, signResult, gspId, tamperMode, onLog])

  // Tenable-style bar chart data (relative sizes, max = 3309)
  const sigBars = [
    { label: "RSA-2048",  value: 256,  max: 3309, color: "bg-red-600",     note: "256 B — ❌ Quantum broken" },
    { label: "ECDSA P-256", value: 64, max: 3309, color: "bg-amber-500",   note: "64 B  — ❌ Quantum broken" },
    { label: "ML-DSA-65", value: 3309, max: 3309, color: "bg-teal-500",    note: "3309 B — ✅ Quantum-safe" },
  ]

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Shield className="w-5 h-5 text-teal-400" />
            <h3 className="text-base font-semibold text-white">
              ML-DSA-65 Digital Signature
            </h3>
            <InfoBadge label="NIST" value="FIPS 204" color="teal" />
            <InfoBadge label="Level" value="3 (128-bit PQ)" color="navy" />
          </div>
          <p className="text-xs text-slate-400">
            Signs the GSP ID with a quantum-safe authority key. Replaces ECDSA / RSA signing.
          </p>
        </div>
      </div>

      {/* Message being signed */}
      <SectionCard accent="teal">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-400">Message to Sign (GSP ID / Pipeline Hash)</span>
          <CopyButton value={gspId} />
        </div>
        <code className="block text-[11px] font-mono text-teal-300 bg-slate-950/60 border border-teal-900/40 rounded-md px-3 py-2 break-all">
          {gspId || "— run the Encryption Pipeline first to generate a GSP ID —"}
        </code>
      </SectionCard>

      {/* Step 1: Keygen */}
      <SectionCard accent="teal">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-teal-500/20 border border-teal-500/40 flex items-center justify-center text-[10px] text-teal-400 font-bold">
              1
            </span>
            Generate Authority Keypair
          </span>
          <button
            onClick={handleGenerateKeys}
            disabled={loading === "keygen"}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-teal-500/20 border border-teal-500/30 text-teal-300 hover:bg-teal-500/30 text-xs font-medium transition-all disabled:opacity-50"
          >
            <RefreshCw className={`w-3 h-3 ${loading === "keygen" ? "animate-spin" : ""}`} />
            {keyPair ? "Regenerate" : "Generate Keypair"}
          </button>
        </div>

        <AnimatePresence>
          {keyPair && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-3"
            >
              <div className="grid grid-cols-2 gap-2 text-xs">
                <InfoBadge label="Public key" value={`${keyPair.publicKey.length} bytes`} color="teal" />
                <InfoBadge label="Secret key" value={`${keyPair.secretKey.length} bytes`} color="amber" />
              </div>
              <HashDisplay label="Public Key (1952 bytes)" value={keyPair.publicKeyHex} accent="teal" />
              <HashDisplay label="Secret Key (masked)" value={keyPair.secretKeyPreview} masked accent="teal" />
            </motion.div>
          )}
        </AnimatePresence>
      </SectionCard>

      {/* Step 2: Sign */}
      <SectionCard accent="navy">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-blue-900/60 border border-blue-700/50 flex items-center justify-center text-[10px] text-sky-400 font-bold">
              2
            </span>
            Sign GSP ID
          </span>
          <button
            onClick={handleSign}
            disabled={!keyPair || !gspId || loading === "sign"}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-blue-900/50 border border-blue-700/40 text-sky-300 hover:bg-blue-800/50 text-xs font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Key className={`w-3 h-3 ${loading === "sign" ? "animate-pulse" : ""}`} />
            {loading === "sign" ? "Signing…" : "Sign GSP ID"}
          </button>
        </div>

        {!keyPair && (
          <p className="text-xs text-slate-500 italic">Generate a keypair first.</p>
        )}

        <AnimatePresence>
          {signResult && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-3"
            >
              <div className="flex flex-wrap gap-2">
                <InfoBadge label="Algorithm" value="ML-DSA-65" color="navy" />
                <InfoBadge label="Size" value={`${signResult.signatureBytes} bytes`} color="teal" />
                <InfoBadge label="Standard" value="FIPS 204" color="sky" />
              </div>
              <HashDisplay label="Signature Preview" value={signResult.signaturePreview} accent="sky" />
              <div className="flex justify-end">
                <CopyButton value={signResult.signatureHex} />
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </SectionCard>

      {/* Step 3: Verify */}
      <SectionCard accent="teal">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="text-sm font-medium text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-[10px] text-emerald-400 font-bold">
              3
            </span>
            Verify Signature
          </span>
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-slate-400 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={tamperMode}
                onChange={(e) => {
                  setTamperMode(e.target.checked)
                  setVerifyResult(null)
                }}
                className="accent-red-600"
              />
              <span className="flex items-center gap-1">
                <AlertTriangle className="w-3 h-3 text-amber-400" />
                Simulate tampered message
              </span>
            </label>
            <button
              onClick={handleVerify}
              disabled={!signResult || loading === "verify"}
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/30 text-xs font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <CheckCircle2 className={`w-3 h-3 ${loading === "verify" ? "animate-pulse" : ""}`} />
              {loading === "verify" ? "Verifying…" : "Verify"}
            </button>
          </div>
        </div>

        <AnimatePresence>
          {verifyResult && (
            <motion.div
              initial={{ opacity: 0, scale: 0.97 }}
              animate={{ opacity: 1, scale: 1 }}
              className={`flex items-center gap-3 p-4 rounded-lg border ${
                verifyResult.valid
                  ? "bg-emerald-500/10 border-emerald-500/30"
                  : "bg-red-600/10 border-red-600/30"
              }`}
            >
              {verifyResult.valid ? (
                <CheckCircle2 className="w-8 h-8 text-emerald-400 shrink-0" />
              ) : (
                <XCircle className="w-8 h-8 text-red-500 shrink-0" />
              )}
              <div>
                <p
                  className={`text-sm font-bold ${
                    verifyResult.valid ? "text-emerald-300" : "text-red-400"
                  }`}
                >
                  {verifyResult.valid
                    ? "SIGNATURE VALID ✓"
                    : "SIGNATURE INVALID ✗ — Message tampered or wrong key"}
                </p>
                <p className="text-xs text-slate-500 mt-0.5">
                  {verifyResult.algorithm} · {verifyResult.fipsStandard} · {verifyResult.timestamp}
                </p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </SectionCard>

      {/* Tenable-style bar chart comparison */}
      <SectionCard accent="navy">
        <div className="flex items-center gap-2 mb-1">
          <BarChart2 className="w-4 h-4 text-teal-400" />
          <h4 className="text-xs font-semibold text-slate-200 uppercase tracking-wider">
            Signature Size — Classical vs Post-Quantum
          </h4>
        </div>
        <div className="space-y-3">
          {sigBars.map((bar) => (
            <ComparisonBar key={bar.label} {...bar} />
          ))}
        </div>

        {/* Tabular legend */}
        <div className="overflow-x-auto mt-2">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-700/50">
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Algorithm</th>
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Sig Size</th>
                <th className="text-left py-2 text-slate-400 font-medium">Quantum Safety</th>
                <th className="text-left py-2 pl-2 text-slate-400 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {[
                { algo: "RSA-2048",   sigSize: "256 bytes",  quantum: "Broken by Shor's", severity: "high"   as const, qs: false },
                { algo: "ECDSA P-256",sigSize: "64 bytes",   quantum: "Broken by Shor's", severity: "high"   as const, qs: false },
                { algo: "ML-DSA-65",  sigSize: "3309 bytes", quantum: "MLWE — quantum-safe", severity: "info" as const, qs: true  },
              ].map((row, i) => (
                <tr
                  key={i}
                  className={`border-b border-slate-800/50 ${
                    row.qs ? "bg-teal-500/5 text-white font-medium" : "text-slate-400"
                  }`}
                >
                  <td className="py-2 pr-4 font-mono">{row.algo}</td>
                  <td className="py-2 pr-4 font-mono">{row.sigSize}</td>
                  <td className="py-2">{row.quantum}</td>
                  <td className="py-2 pl-2">
                    <span className={`flex items-center gap-1.5 text-[11px] font-medium ${row.qs ? "text-emerald-400" : "text-red-400"}`}>
                      <SeverityDot level={row.qs ? "info" : "high"} />
                      {row.qs ? "Safe" : "Vulnerable"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-[10px] text-slate-500">
          ML-DSA-65 signatures are larger (~3.3 KB vs ~64 B for ECDSA) — the size/security tradeoff of lattice-based PQC.
        </p>
      </SectionCard>

      <AlgorithmExplainer
        title="How ML-DSA (Dilithium) works"
        items={[
          {
            icon: <Shield className="w-3 h-3" />,
            text: "ML-DSA stands for Module Lattice-based Digital Signature Algorithm. NIST FIPS 204 standard, finalized 2024.",
            severity: "info",
          },
          {
            icon: <Key className="w-3 h-3" />,
            text: "Security basis: hardness of Module Learning With Errors (MLWE) + Module Short Integer Solution (MSIS). No known quantum algorithm solves these efficiently.",
            severity: "info",
          },
          {
            icon: <Zap className="w-3 h-3" />,
            text: "Shor's algorithm breaks RSA and ECDSA by solving integer factoring / discrete logarithm in polynomial time. MLWE has no such quantum shortcut.",
            severity: "high",
          },
          {
            icon: <Lock className="w-3 h-3" />,
            text: 'ML-DSA-65 achieves NIST security level 3 — equivalent to 128-bit post-quantum security.',
            severity: "info",
          },
          {
            icon: <RefreshCw className="w-3 h-3" />,
            text: "Key sizes: Public key 1952 B, Secret key 4032 B, Signature 3309 B. Larger than classical but required for quantum resistance.",
            severity: "medium",
          },
        ]}
      />
    </div>
  )
}

// ─── ML-KEM Panel ─────────────────────────────────────────────────────────────

function MlKemPanel({ onLog }: { onLog?: PqcLayerProps["onLog"] }) {
  const [keyPair, setKeyPair] = useState<KemKeyPair | null>(null)
  const [encapResult, setEncapResult] = useState<KemEncapResult | null>(null)
  const [decapResult, setDecapResult] = useState<KemDecapResult | null>(null)
  const [message, setMessage] = useState("Demo message for the verifier")
  const [changeOnTheWay, setChangeOnTheWay] = useState(false)
  const [delivery, setDelivery] = useState<{ ciphertextHex: string; opened: string | null } | null>(null)
  const [loading, setLoading] = useState<string | null>(null)

  const handleGenerateKeys = useCallback(() => {
    setLoading("keygen")
    setEncapResult(null)
    setDecapResult(null)
    setDelivery(null)
    setTimeout(() => {
      setKeyPair(generateKemKeyPair())
      setLoading(null)
      onLog?.({
        action: "PQC_KEM_KEYGEN",
        status: "success",
        details: "ML-KEM-768 verifier keypair generated (FIPS 203)",
      })
    }, 300)
  }, [onLog])

  const handleEncapsulate = useCallback(() => {
    if (!keyPair) return
    setLoading("encap")
    setDecapResult(null)
    setTimeout(() => {
      const result = kemEncapsulate(keyPair.publicKey)
      setEncapResult(result)
      setLoading(null)
      onLog?.({
        action: "PQC_KEM_ENCAP",
        status: "success",
        details: `ML-KEM-768 encapsulation complete. Ciphertext: ${result.ciphertextBytes} bytes`,
      })
    }, 500)
  }, [keyPair, onLog])

  const handleDecapsulate = useCallback(() => {
    if (!keyPair || !encapResult) return
    setLoading("decap")
    setTimeout(() => {
      const result = kemDecapsulate(
        encapResult.ciphertext,
        keyPair.secretKey,
        encapResult.sharedSecret
      )
      setDecapResult(result)
      setLoading(null)
      onLog?.({
        action: "PQC_KEM_DECAP",
        status: result.matches ? "success" : "failure",
        details: `ML-KEM-768 decapsulation: secrets ${result.matches ? "MATCH ✓" : "MISMATCH ✗"}`,
      })
    }, 500)
  }, [keyPair, encapResult, onLog])

  const handleSend = async () => {
    if (!keyPair) return
    setLoading("send")
    try {
      const sealed = await seal(keyPair.publicKey, new TextEncoder().encode(message))
      if (changeOnTheWay) sealed.ciphertext[0] ^= 1
      const opened = await openSealed(keyPair.secretKey, sealed)
      setDelivery({
        ciphertextHex: toHex(sealed.ciphertext),
        opened: opened && new TextDecoder().decode(opened),
      })
      onLog?.({
        action: "PQC_KEM_MESSAGE",
        status: opened ? "success" : "failure",
        details: opened ? "Encrypted message opened by the verifier" : "Encrypted message refused: it was changed",
      })
    } finally {
      setLoading(null)
    }
  }

  // Tenable-style bar chart for ciphertext sizes
  const ctBars = [
    { label: "RSA-OAEP-2048", value: 256,  max: 1088, color: "bg-red-600",   note: "256 B  — ❌ Quantum broken" },
    { label: "ECDH P-256",    value: 65,   max: 1088, color: "bg-amber-500", note: "65 B   — ❌ Quantum broken" },
    { label: "ML-KEM-768",    value: 1088, max: 1088, color: "bg-teal-500",  note: "1088 B — ✅ Quantum-safe" },
  ]

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex items-start gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Lock className="w-5 h-5 text-teal-400" />
            <h3 className="text-base font-semibold text-white">
              ML-KEM-768 Key Encapsulation
            </h3>
            <InfoBadge label="NIST" value="FIPS 203" color="navy" />
            <InfoBadge label="Level" value="3 (128-bit PQ)" color="teal" />
          </div>
          <p className="text-xs text-slate-400">
            Securely wraps a shared secret for the passport verifier using quantum-safe KEM. Replaces ECDH / RSA key exchange.
          </p>
        </div>
      </div>

      {/* Flow diagram */}
      <div className="rounded-lg border border-teal-900/40 bg-slate-950/50 p-4">
        <p className="text-[10px] text-teal-500/70 font-mono mb-3 uppercase tracking-wider">
          Key Encapsulation Flow
        </p>
        <div className="flex items-center gap-2 text-xs overflow-x-auto pb-1">
          {[
            { label: "Recipient", sublabel: "keygen()", color: "navy" },
            { label: "→ pubKey →", sublabel: "shared over network", color: "slate" },
            { label: "Sender", sublabel: "encapsulate(pubKey)", color: "teal" },
            { label: "→ ciphertext →", sublabel: "sent to recipient", color: "slate" },
            { label: "Recipient", sublabel: "decapsulate(ct, sk)", color: "emerald" },
          ].map((step, i) => (
            <div key={i} className="shrink-0 text-center">
              {step.color !== "slate" ? (
                <div
                  className={`px-3 py-1.5 rounded-lg border ${
                    step.color === "navy"
                      ? "bg-blue-900/50 border-blue-700/40 text-sky-300"
                      : step.color === "teal"
                      ? "bg-teal-900/50 border-teal-700/40 text-teal-300"
                      : "bg-emerald-900/40 border-emerald-700/40 text-emerald-300"
                  }`}
                >
                  <p className="font-medium">{step.label}</p>
                  <p className="text-[10px] opacity-70 mt-0.5">{step.sublabel}</p>
                </div>
              ) : (
                <div className="text-slate-500 px-1">
                  <p>{step.label}</p>
                  <p className="text-[10px] opacity-60">{step.sublabel}</p>
                </div>
              )}
            </div>
          ))}
        </div>
        <p className="text-[10px] text-slate-500 mt-3">
          Both sides end up with the same 32-byte sharedSecret → HKDF-SHA-256 derives an AES-256-GCM key → encrypt a message (step 4)
        </p>
      </div>

      {/* Step 1: Keygen */}
      <SectionCard accent="navy">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-blue-900/60 border border-blue-700/50 flex items-center justify-center text-[10px] text-sky-400 font-bold">
              1
            </span>
            Verifier: Generate KEM Keypair
          </span>
          <button
            onClick={handleGenerateKeys}
            disabled={loading === "keygen"}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-blue-900/50 border border-blue-700/40 text-sky-300 hover:bg-blue-800/50 text-xs font-medium transition-all disabled:opacity-50"
          >
            <RefreshCw className={`w-3 h-3 ${loading === "keygen" ? "animate-spin" : ""}`} />
            {keyPair ? "Regenerate" : "Generate KEM Keypair"}
          </button>
        </div>

        <AnimatePresence>
          {keyPair && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-3"
            >
              <div className="flex flex-wrap gap-2">
                <InfoBadge label="Public key" value={`${keyPair.publicKey.length} bytes`} color="teal" />
                <InfoBadge label="Secret key" value={`${keyPair.secretKey.length} bytes`} color="amber" />
              </div>
              <HashDisplay label="Public Key (1184 bytes)" value={keyPair.publicKeyHex} accent="sky" />
              <HashDisplay label="Secret Key (masked)" value={keyPair.secretKeyPreview} masked accent="sky" />
            </motion.div>
          )}
        </AnimatePresence>
      </SectionCard>

      {/* Step 2: Encapsulate */}
      <SectionCard accent="teal">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-teal-500/20 border border-teal-500/40 flex items-center justify-center text-[10px] text-teal-400 font-bold">
              2
            </span>
            Sender: Encapsulate Secret
          </span>
          <button
            onClick={handleEncapsulate}
            disabled={!keyPair || loading === "encap"}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-teal-500/20 border border-teal-500/30 text-teal-300 hover:bg-teal-500/30 text-xs font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Lock className={`w-3 h-3 ${loading === "encap" ? "animate-pulse" : ""}`} />
            {loading === "encap" ? "Encapsulating…" : "Encapsulate"}
          </button>
        </div>

        <AnimatePresence>
          {encapResult && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-3"
            >
              <div className="flex flex-wrap gap-2">
                <InfoBadge label="Ciphertext" value={`${encapResult.ciphertextBytes} bytes`} color="teal" />
                <InfoBadge label="Shared secret" value="32 bytes" color="emerald" />
                <InfoBadge label="Standard" value="FIPS 203" color="sky" />
              </div>
              <HashDisplay label={`Ciphertext (${encapResult.ciphertextBytes} bytes) — sent to verifier`} value={encapResult.ciphertextPreview} accent="teal" />
              <HashDisplay label="Shared Secret (sender side) — used to derive AES-256 key" value={encapResult.sharedSecretHex} accent="teal" />
            </motion.div>
          )}
        </AnimatePresence>
      </SectionCard>

      {/* Step 3: Decapsulate */}
      <SectionCard accent="teal">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-emerald-500/20 border border-emerald-500/40 flex items-center justify-center text-[10px] text-emerald-400 font-bold">
              3
            </span>
            Verifier: Decapsulate Secret
          </span>
          <button
            onClick={handleDecapsulate}
            disabled={!encapResult || loading === "decap"}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/30 text-xs font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Unlock className={`w-3 h-3 ${loading === "decap" ? "animate-pulse" : ""}`} />
            {loading === "decap" ? "Decapsulating…" : "Decapsulate"}
          </button>
        </div>

        <AnimatePresence>
          {decapResult && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-4"
            >
              <HashDisplay label="Recovered Shared Secret (verifier side)" value={decapResult.sharedSecretHex} accent="teal" />
              <div
                className={`flex items-center gap-3 p-4 rounded-lg border ${
                  decapResult.matches
                    ? "bg-emerald-500/10 border-emerald-500/30"
                    : "bg-red-600/10 border-red-600/30"
                }`}
              >
                {decapResult.matches ? (
                  <CheckCircle2 className="w-8 h-8 text-emerald-400 shrink-0" />
                ) : (
                  <XCircle className="w-8 h-8 text-red-500 shrink-0" />
                )}
                <div>
                  <p
                    className={`text-sm font-bold ${
                      decapResult.matches ? "text-emerald-300" : "text-red-400"
                    }`}
                  >
                    {decapResult.matches
                      ? "SHARED SECRETS MATCH ✓"
                      : "SECRETS DO NOT MATCH ✗"}
                  </p>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {decapResult.algorithm} · {decapResult.fipsStandard} · {decapResult.timestamp}
                  </p>
                  {decapResult.matches && (
                    <p className="text-xs text-emerald-400/70 mt-1">
                      Both sides now hold the same 32-byte secret. Step 4 uses a new one to encrypt a message.
                    </p>
                  )}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </SectionCard>

      {/* Step 4: Encrypt a message */}
      <SectionCard accent="navy">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-white flex items-center gap-2">
            <span className="w-5 h-5 rounded-full bg-blue-900/60 border border-blue-700/50 flex items-center justify-center text-[10px] text-sky-400 font-bold">
              4
            </span>
            Sender: Encrypt a Message
          </span>
          <button
            onClick={handleSend}
            disabled={!keyPair || loading === "send"}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-blue-900/50 border border-blue-700/40 text-sky-300 hover:bg-blue-800/50 text-xs font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Lock className="w-3 h-3" />
            Encrypt and Send
          </button>
        </div>
        <input
          type="text"
          aria-label="Message to encrypt"
          value={message}
          onChange={(e) => {
            setMessage(e.target.value)
            setDelivery(null)
          }}
          className="w-full px-3 py-2 rounded-md bg-slate-950/60 border border-blue-900/50 text-xs text-white focus:outline-none focus:ring-1 focus:ring-sky-500/50"
        />
        <label className="flex items-center gap-2 text-xs text-slate-400">
          <input
            type="checkbox"
            checked={changeOnTheWay}
            onChange={(e) => {
              setChangeOnTheWay(e.target.checked)
              setDelivery(null)
            }}
          />
          Change one bit on the way
        </label>
        {delivery && (
          <div className="space-y-3" role="status">
            <HashDisplay label="What travels: AES-256-GCM ciphertext" value={delivery.ciphertextHex} accent="sky" />
            <p className={`text-sm font-bold ${delivery.opened === null ? "text-red-400" : "text-emerald-300"}`}>
              {delivery.opened === null
                ? "REFUSED ✗ The message was changed"
                : `OPENED ✓ The verifier reads: ${delivery.opened}`}
            </p>
          </div>
        )}
        <p className="text-[10px] text-slate-500">
          Uses a fresh ML-KEM-768 secret for each message. This hides the message but does not show who sent it.
        </p>
      </SectionCard>

      {/* Tenable-style bar chart for KEM */}
      <SectionCard accent="navy">
        <div className="flex items-center gap-2 mb-1">
          <BarChart2 className="w-4 h-4 text-teal-400" />
          <h4 className="text-xs font-semibold text-slate-200 uppercase tracking-wider">
            Ciphertext Size — Classical vs Post-Quantum
          </h4>
        </div>
        <div className="space-y-3">
          {ctBars.map((bar) => (
            <ComparisonBar key={bar.label} {...bar} />
          ))}
        </div>

        <div className="overflow-x-auto mt-2">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-700/50">
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Algorithm</th>
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Ciphertext</th>
                <th className="text-left py-2 text-slate-400 font-medium">Quantum Safety</th>
                <th className="text-left py-2 pl-2 text-slate-400 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {[
                { algo: "RSA-OAEP-2048", ctSize: "256 bytes",  quantum: "Broken by Shor's",   qs: false },
                { algo: "ECDH P-256",    ctSize: "65 bytes",   quantum: "Broken by Shor's",   qs: false },
                { algo: "ML-KEM-768",    ctSize: "1088 bytes", quantum: "MLWE — quantum-safe", qs: true  },
              ].map((row, i) => (
                <tr
                  key={i}
                  className={`border-b border-slate-800/50 ${
                    row.qs ? "bg-teal-500/5 text-white font-medium" : "text-slate-400"
                  }`}
                >
                  <td className="py-2 pr-4 font-mono">{row.algo}</td>
                  <td className="py-2 pr-4 font-mono">{row.ctSize}</td>
                  <td className="py-2">{row.quantum}</td>
                  <td className="py-2 pl-2">
                    <span className={`flex items-center gap-1.5 text-[11px] font-medium ${row.qs ? "text-emerald-400" : "text-red-400"}`}>
                      <SeverityDot level={row.qs ? "info" : "high"} />
                      {row.qs ? "Safe" : "Vulnerable"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <AlgorithmExplainer
        title="How ML-KEM (Kyber) works"
        items={[
          {
            icon: <Lock className="w-3 h-3" />,
            text: "ML-KEM stands for Module Lattice-based Key Encapsulation Mechanism. NIST FIPS 203 standard, finalized 2024 (formerly CRYSTALS-Kyber).",
            severity: "info",
          },
          {
            icon: <Key className="w-3 h-3" />,
            text: "Security basis: hardness of the Module Learning With Errors (MLWE) problem. No quantum algorithm can efficiently solve lattice problems.",
            severity: "info",
          },
          {
            icon: <Zap className="w-3 h-3" />,
            text: '"Harvest now, decrypt later": adversaries record ECDH-encrypted data today and decrypt it once quantum computers arrive. ML-KEM ciphertext is safe even after quantum computers exist.',
            severity: "high",
          },
          {
            icon: <Shield className="w-3 h-3" />,
            text: "ML-KEM-768 provides NIST security level 3 (≈AES-192). pubKey 1184 B, secretKey 2400 B, ciphertext 1088 B, sharedSecret 32 B.",
            severity: "medium",
          },
          {
            icon: <Unlock className="w-3 h-3" />,
            text: "Unlike classic Diffie-Hellman, ML-KEM is a KEM not a key agreement — the sender generates a random secret and encapsulates it. No interactive negotiation.",
            severity: "info",
          },
        ]}
      />
    </div>
  )
}

// ─── Main Component ───────────────────────────────────────────────────────────

export default function PqcLayer({ gspData, onLog }: PqcLayerProps) {
  const [activePanel, setActivePanel] = useState<"dsa" | "kem">("dsa")

  const messageToSign =
    gspData?.gspId ||
    gspData?.inputHash ||
    "GSP-DEMO-A3M9KQ2R-1F4C (run pipeline to use real GSP ID)"

  // Real signatures say nothing about whether the signed text itself is real.
  const messageNote = gspData?.simulated
    ? "The text to sign is simulated: random text from the pipeline's simulated mode."
    : !gspData?.gspId && !gspData?.inputHash
      ? "The text to sign is a placeholder, because the pipeline has not been run."
      : null

  const panels = [
    {
      id: "dsa" as const,
      label: "ML-DSA-65",
      sublabel: "Digital Signature",
      standard: "FIPS 204",
      icon: <Shield className="w-4 h-4" />,
    },
    {
      id: "kem" as const,
      label: "ML-KEM-768",
      sublabel: "Key Encapsulation",
      standard: "FIPS 203",
      icon: <Lock className="w-4 h-4" />,
    },
  ]

  return (
    <div className="space-y-6">
      {/* Page header — Tenable palette gradient */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-2xl border border-teal-900/50 bg-gradient-to-br from-slate-950 via-blue-950/60 to-teal-950/40 backdrop-blur-sm p-6"
      >
        <div className="flex items-start gap-4">
          <div className="p-3 rounded-xl bg-gradient-to-br from-teal-900/60 to-blue-900/60 border border-teal-800/40">
            <Shield className="w-8 h-8 text-teal-400" />
          </div>
          <div className="flex-1">
            <h2 className="text-2xl font-bold text-white mb-1">
              Post-Quantum Cryptography Layer
            </h2>
            <p className="text-sm text-slate-400 max-w-2xl">
              NIST-standardized quantum-safe algorithms protecting the GSP platform against future
              quantum computer attacks. Implements{" "}
              <span className="text-teal-400 font-medium">ML-DSA-65 (FIPS 204)</span> for digital
              signatures and{" "}
              <span className="text-sky-400 font-medium">ML-KEM-768 (FIPS 203)</span> for key
              encapsulation — the direct quantum-safe replacements for ECDSA and ECDH.
            </p>
            <div className="flex flex-wrap gap-2 mt-3">
              <InfoBadge label="Library" value="@noble/post-quantum" color="teal" />
              <InfoBadge label="SHA-256" value="✅ Quantum-resistant" color="sky" />
              <InfoBadge label="ECDSA/RSA" value="❌ Broken by Shor's" color="red" />
              <InfoBadge label="ML-DSA / ML-KEM" value="✅ NIST 2024" color="emerald" />
            </div>

            {/* Mini Tenable-style summary row */}
            <div className="mt-4 grid grid-cols-4 gap-3">
              {[
                { label: "Not Using PQC",  value: "RSA/ECDSA", color: "text-red-400",     dot: "high"    as const },
                { label: "Using PQC",      value: "ML-DSA-65", color: "text-teal-400",    dot: "info"    as const },
                { label: "KEM Standard",   value: "FIPS 203",  color: "text-sky-400",     dot: "info"    as const },
                { label: "Sig Standard",   value: "FIPS 204",  color: "text-emerald-400", dot: "low"     as const },
              ].map((item) => (
                <div key={item.label} className="rounded-lg bg-slate-900/50 border border-slate-800/50 p-3 text-center">
                  <div className="flex items-center justify-center gap-1.5 mb-1">
                    <SeverityDot level={item.dot} />
                    <span className="text-[10px] text-slate-500 uppercase tracking-wide">{item.label}</span>
                  </div>
                  <p className={`text-sm font-bold font-mono ${item.color}`}>{item.value}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </motion.div>

      <div role="note" className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/10 text-sm text-amber-200 space-y-1">
        <p>
          These are real library operations with temporary keys made in this tab. This is a demonstration, not the
          university issuer: a “VALID” result here does not make a credential. Signed credentials are on the Identity
          Register tab.
        </p>
        {messageNote && <p className="font-semibold">{messageNote}</p>}
      </div>

      {/* Panel switcher */}
      <div className="flex gap-3">
        {panels.map((panel) => (
          <button
            key={panel.id}
            onClick={() => setActivePanel(panel.id)}
            className={`flex-1 flex items-center gap-3 p-4 rounded-xl border transition-all duration-200 text-left ${
              activePanel === panel.id
                ? panel.id === "dsa"
                  ? "bg-teal-900/40 border-teal-600/50 shadow-lg shadow-teal-900/30"
                  : "bg-blue-900/40 border-blue-700/50 shadow-lg shadow-blue-900/30"
                : "bg-slate-900/40 border-slate-700/40 hover:border-slate-600/40"
            }`}
          >
            <div
              className={`p-2 rounded-lg ${
                activePanel === panel.id
                  ? panel.id === "dsa"
                    ? "bg-teal-500/20 text-teal-400"
                    : "bg-sky-500/20 text-sky-400"
                  : "bg-slate-700/40 text-slate-500"
              }`}
            >
              {panel.icon}
            </div>
            <div>
              <p
                className={`text-sm font-semibold ${
                  activePanel === panel.id ? "text-white" : "text-slate-400"
                }`}
              >
                {panel.label}
              </p>
              <p className="text-xs text-slate-500">
                {panel.sublabel} · {panel.standard}
              </p>
            </div>
          </button>
        ))}
      </div>

      {/* Active panel */}
      <AnimatePresence mode="wait">
        <motion.div
          key={activePanel}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -12 }}
          transition={{ duration: 0.25 }}
        >
          {activePanel === "dsa" ? (
            <MlDsaPanel gspId={messageToSign} onLog={onLog} />
          ) : (
            <MlKemPanel onLog={onLog} />
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  )
}
