// Shared domain types for the GSP Security Platform.

export type StageId = "input" | "civ" | "hmac" | "checksum" | "output"

export type ProvenanceSource = "simulated" | "derived"

export interface StageOutput {
  value: string
  timestamp: string
  provenance: {
    source: ProvenanceSource
    detail?: string | null
  }
}

export type PipelineOutputs = Partial<Record<StageId, StageOutput>>

/** Data produced by the Input Validator and enriched by later steps. */
export interface GspData {
  inputType?: string
  value?: string
  hash?: string
  timestamp?: string
  biometricHash?: string
  // ID card fields
  name?: string
  role?: string
  region?: string
  company?: string
  validFrom?: string
  validTo?: string
  /** Masked: only the last four digits, e.g. "XXXX XXXX 7058" */
  aadhaar?: string
}

/** Live ID card fields pushed while the user types. */
export type CardDetails = Pick<GspData, "name" | "role" | "region" | "company" | "aadhaar" | "validFrom" | "validTo">

export interface IdCardData extends GspData {
  capturedImage?: string
}

export interface BiometricData {
  hash: string
  type: string
  image: string
}

export interface AuditLogEntry {
  id: number
  timestamp: string
  action: string
  status: string
  details?: string
  stageId?: string
  pipelineId?: string
  value?: string | null
}

/** Log payload accepted by the page's log handler (id/timestamp are filled in). */
export type NewAuditLog = Omit<AuditLogEntry, "id" | "timestamp"> & { timestamp?: string }

export type StageStatus = "idle" | "running" | "success"

declare global {
  interface Window {
    __GSP_AUDIT__?: AuditLogEntry[]
  }
}
