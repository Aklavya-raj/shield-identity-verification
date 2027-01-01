// Shapes returned by the local SHIELD service. Each reply is checked against
// these at run time, so a mismatch is reported instead of shown as real data.
// Keep in step with backend/schemas/.

import { z } from "zod"

const time = z.iso.datetime({ offset: true })

export const healthSchema = z.object({
  status: z.enum(["ok", "not_ready"]),
  database: z.enum(["ok", "needs_migration", "unavailable"]),
  issuer_configured: z.boolean(),
  version: z.string(),
})

export const issuerTokenSchema = z.object({ token: z.string().min(1), expires_at: time })

export const studentSchema = z.object({
  id: z.string(),
  reference: z.string(),
  display_name: z.string(),
  created_at: time,
  updated_at: time,
})

export const faceStatusSchema = z.object({ enrolled: z.boolean(), enrolled_at: time.nullable() })

export const publicKeySchema = z.object({
  id: z.string(),
  student_id: z.string(),
  algorithm: z.literal("ML-DSA-65"),
  fingerprint: z.string(),
  created_at: time,
})

const credentialState = z.enum(["active", "expired", "revoked"])

export const revocationReasons = ["key_compromised", "left_university", "issued_in_error", "replaced"] as const

export const credentialSchema = z.object({
  id: z.string(),
  student_id: z.string(),
  key_id: z.string(),
  version: z.number().int(),
  state: credentialState,
  issued_at: time,
  expires_at: time,
  revoked_at: time.nullable(),
  revocation_reason: z.enum(revocationReasons).nullable(),
  signed: z.boolean(),
})

/** The exact signed text and its base64 signature. */
export const signedCredentialSchema = z.object({ payload: z.string(), signature: z.string() })

export const credentialCheckSchema = z.object({
  valid: z.boolean(),
  reason: z
    .enum([
      "credential_malformed",
      "issuer_not_trusted",
      "signature_invalid",
      "credential_unknown",
      "register_mismatch",
      "credential_revoked",
      "credential_expired",
      "reference_out_of_date",
    ])
    .nullable(),
  checks: z.array(
    z.object({
      name: z.enum([
        "format",
        "trusted_issuer",
        "issuer_signature",
        "in_register",
        "not_revoked",
        "not_expired",
        "details_current",
      ]),
      passed: z.boolean(),
    }),
  ),
  credential_id: z.string().nullable(),
  checked_at: time,
})

export const credentialStatusSchema = z.object({ id: z.string(), state: credentialState, checked_at: time })

export const decisionSchema = z.object({
  id: z.string(),
  session_id: z.string(),
  credential_id: z.string().nullable(),
  result: z.enum(["GRANT", "DENY", "REVIEW"]),
  reason: z.string(),
  policy_version: z.string(),
  checks: z.record(z.string(), z.enum(["passed", "failed", "missing", "not_reached"])).nullable(),
  /** Why the face check passed, failed or did not happen. */
  face_result: z.string().nullable(),
  decided_at: time,
})

export const verificationSessionSchema = z.object({
  id: z.string(),
  verifier_id: z.string(),
  purpose: z.string(),
  state: z.enum(["open", "decided", "expired"]),
  created_at: time,
  expires_at: time,
  decision: decisionSchema.nullable(),
})

export const challengeSchema = z.object({
  id: z.string(),
  session_id: z.string(),
  nonce: z.string(),
  verifier_id: z.string(),
  purpose: z.string(),
  expires_at: time,
})

export const strategies = ["fixed_order", "rule_order", "information_gain", "gain_per_second"] as const

export const adviceSchema = z.object({
  session_id: z.string(),
  strategy: z.enum(strategies),
  permitted: z.array(z.string()),
  unavailable: z.array(z.object({ check: z.string(), reason: z.string() })),
  ranking: z.array(
    z.object({
      check: z.string(),
      gain_bits: z.number().nullable(),
      seconds: z.number().nullable(),
      seconds_basis: z.string().nullable(),
      reason: z.string(),
    }),
  ),
  /** Null when no check is suggested. */
  recommended: z.string().nullable(),
  reason: z.string(),
  attack_estimate: z.number().nullable(),
  ask_from: z.number().nullable(),
  low_confidence: z.boolean(),
  /** What the policy says so far. Only a decision is final. */
  policy_result_now: z.enum(["GRANT", "DENY", "REVIEW"]),
  policy_reason_now: z.string(),
  policy_version: z.string(),
})

export const policySchema = z.object({
  version: z.string(),
  text: z.string(),
  required: z.array(z.string()),
  optional: z.array(z.string()),
  states: z.number().int(),
  findings: z.array(z.object({ statement: z.string(), status: z.enum(["proved", "violated", "inconclusive"]) })),
})

export const auditEventSchema = z.object({
  sequence: z.number().int(),
  occurred_at: time,
  action: z.string(),
  result: z.enum(["success", "rejected"]),
  reason: z.string().nullable(),
  subject_id: z.string().nullable(),
  previous_hash: z.string(),
  hash: z.string(),
})

export const auditCheckSchema = z.object({
  valid: z.boolean(),
  events: z.number().int(),
  first_invalid_sequence: z.number().int().nullable(),
})

export const errorSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    fields: z.array(z.object({ field: z.string(), message: z.string() })),
  }),
})

export type Health = z.infer<typeof healthSchema>
export type IssuerToken = z.infer<typeof issuerTokenSchema>
export type Student = z.infer<typeof studentSchema>
export type FaceStatus = z.infer<typeof faceStatusSchema>
export type PublicKey = z.infer<typeof publicKeySchema>
export type Credential = z.infer<typeof credentialSchema>
export type SignedCredential = z.infer<typeof signedCredentialSchema>
export type CredentialCheck = z.infer<typeof credentialCheckSchema>
export type CredentialStatus = z.infer<typeof credentialStatusSchema>
export type RevocationReason = (typeof revocationReasons)[number]
export type Decision = z.infer<typeof decisionSchema>
export type VerificationSession = z.infer<typeof verificationSessionSchema>
export type Challenge = z.infer<typeof challengeSchema>
export type PolicyInfo = z.infer<typeof policySchema>
export type Strategy = (typeof strategies)[number]
export type Advice = z.infer<typeof adviceSchema>
/** What staff saw when they compared the person with their university card. */
export type StaffCard = "matches" | "differs"
export interface AdviceQuestion {
  strategy: Strategy
  /** Leave a sign out when it is not known. */
  visit: { new_network?: boolean; new_country?: boolean }
  photoTaken: boolean
  staffCard: StaffCard | null
}
/** The wallet's reply to a challenge. */
export interface HolderProof {
  challengeId: string
  signature: Uint8Array
}
export type AuditEvent = z.infer<typeof auditEventSchema>
export type AuditCheck = z.infer<typeof auditCheckSchema>
export type ErrorField = z.infer<typeof errorSchema>["error"]["fields"][number]
