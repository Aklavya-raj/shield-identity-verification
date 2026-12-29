"use client"

import { useState } from "react"
import { motion } from "framer-motion"
import { QRCodeCanvas } from "qrcode.react"
import type { GspData } from "@/lib/types"

interface QRGeneratorProps {
  gspData: GspData | null
  onQRGenerated?: () => void
}

export default function QRGenerator({ gspData, onQRGenerated }: QRGeneratorProps) {
  const [qrValue, setQrValue] = useState("")

  const generateQR = () => {
    if (!gspData) return

    const qrData = JSON.stringify({
      type: "GSP_PASSPORT",
      timestamp: new Date().toISOString(),
      inputType: gspData.inputType,
      hash: gspData.hash,
      version: "1.0",
    })

    setQrValue(qrData)
    onQRGenerated?.()
  }

  return (
    <div className="space-y-8">
      {/* QR Code Display */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="rounded-xl p-8 backdrop-blur-xl bg-gradient-to-br from-slate-900/50 to-slate-900/30 border border-slate-700/50"
      >
        <h3 className="text-xl font-bold text-white mb-6">QR Code Generation</h3>

        {qrValue ? (
          <div className="space-y-6">
            {/* QR Code Canvas */}
            <motion.div
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.4 }}
              className="flex justify-center p-8 rounded-xl bg-white"
            >
              <QRCodeCanvas value={qrValue} size={256} level="H" includeMargin={true} />
            </motion.div>

            {/* QR Details */}
            <div className="p-4 rounded-lg bg-slate-800/50 border border-slate-700/50">
              <p className="text-sm text-slate-400 mb-2">Encoded Data:</p>
              <p className="text-xs font-mono text-slate-300 break-all">{qrValue}</p>
            </div>

            <p role="note" className="p-4 rounded-lg bg-amber-500/10 border border-amber-500/30 text-sm text-amber-200">
              Not verified. This code is not signed, and anyone can copy it, so it cannot prove who someone is. To check a
              person, use the Identity Register tab: it checks the issuer&apos;s signature and asks the holder to prove
              their key.
            </p>
          </div>
        ) : (
          <div className="text-center py-12">
            <motion.div
              animate={{ scale: [1, 1.1, 1] }}
              transition={{ duration: 2, repeat: Number.POSITIVE_INFINITY }}
              className="w-20 h-20 rounded-full bg-slate-800 border-2 border-slate-700 mx-auto mb-4 flex items-center justify-center"
            >
              <span className="text-4xl">⊡</span>
            </motion.div>
            <p className="text-slate-400 mb-6">No QR code generated yet</p>
            <motion.button
              onClick={generateQR}
              disabled={!gspData}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              className="px-8 py-3 rounded-lg font-semibold bg-gradient-to-r from-cyan-500 to-blue-500 text-white hover:shadow-lg hover:shadow-cyan-500/50 transition-all duration-300 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Generate QR Code
            </motion.button>
            {!gspData && (
              <p className="text-amber-400 text-sm mt-4">Generate input data first in "Input Validator" tab</p>
            )}
          </div>
        )}
      </motion.div>
    </div>
  )
}
