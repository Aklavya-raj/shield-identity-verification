"use client"

import { motion } from "framer-motion"
import { useMemo } from "react"
import type { AuditLogEntry, GspData } from "@/lib/types"

interface SecurityDashboardProps {
  gspData: GspData | null
  auditLog: AuditLogEntry[]
}

export default function SecurityDashboard({ gspData, auditLog }: SecurityDashboardProps) {
  const stats = useMemo(() => {
    const totalOperations = auditLog.length
    const successfulOps = auditLog.filter((log) => log.status === "success").length
    const successRate = totalOperations > 0 ? ((successfulOps / totalOperations) * 100).toFixed(1) : "none"
    return [
      { label: "Steps recorded", value: totalOperations, unit: "", note: "on this page since it was opened" },
      { label: "Successful", value: successfulOps, unit: "", note: "of those steps" },
      { label: "Share successful", value: successRate, unit: totalOperations > 0 ? "%" : "", note: "no steps yet means no share" },
    ]
  }, [auditLog])

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        staggerChildren: 0.1,
        delayChildren: 0.2,
      },
    },
  }

  const itemVariants = {
    hidden: { opacity: 0, y: 20 },
    visible: {
      opacity: 1,
      y: 0,
      transition: { duration: 0.5 },
    },
  }

  return (
    <div className="space-y-8">
      {/* Stats Grid */}
      <motion.div
        variants={containerVariants}
        initial="hidden"
        animate="visible"
        className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"
      >
        {stats.map((stat, index) => (
          <motion.div
            key={index}
            variants={itemVariants}
            whileHover={{ y: -5 }}
            className="group relative overflow-hidden rounded-xl p-6 backdrop-blur-xl bg-gradient-to-br from-cyan-500/10 via-slate-900/30 to-purple-500/10 border border-cyan-500/20 hover:border-cyan-400/50 transition-all duration-300"
          >
            {/* Animated border glow */}
            <div className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-300 bg-gradient-to-r from-cyan-500/20 via-transparent to-purple-500/20 pointer-events-none" />

            <div className="relative z-10">
              <p className="text-slate-400 text-sm font-medium uppercase tracking-wider mb-2">{stat.label}</p>
              <div className="flex items-baseline gap-2 mb-3">
                <span className="text-4xl font-bold text-cyan-400">{stat.value}</span>
                <span className="text-sm text-slate-500">{stat.unit}</span>
              </div>
              <p className="text-xs text-slate-400">{stat.note}</p>
            </div>

          </motion.div>
        ))}
      </motion.div>

      {/* Info Box */}
      {gspData && (
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.4 }}
          className="rounded-xl p-6 backdrop-blur-xl bg-gradient-to-r from-cyan-500/10 to-blue-500/10 border border-cyan-500/30"
        >
          <h3 className="text-lg font-bold text-cyan-400 mb-3">Current GSP Data</h3>
          <div className="space-y-2 text-sm text-slate-300 font-mono">
            <p>
              Type: <span className="text-cyan-300">{gspData.inputType}</span>
            </p>
            <p>
              Hash: <span className="text-cyan-300">{gspData.hash?.substring(0, 32)}...</span>
            </p>
            <p>
              Status: <span className="text-amber-300">Hashed, not verified</span>
            </p>
          </div>
        </motion.div>
      )}
    </div>
  )
}
