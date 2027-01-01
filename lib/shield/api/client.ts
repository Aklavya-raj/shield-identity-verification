// Typed client for the local SHIELD service.

import { z } from "zod"
import {
  adviceSchema,
  auditCheckSchema,
  auditEventSchema,
  challengeSchema,
  credentialCheckSchema,
  credentialSchema,
  credentialStatusSchema,
  decisionSchema,
  errorSchema,
  faceStatusSchema,
  healthSchema,
  issuerTokenSchema,
  policySchema,
  publicKeySchema,
  signedCredentialSchema,
  studentSchema,
  verificationSessionSchema,
} from "./types"
import type {
  Advice,
  AdviceQuestion,
  AuditCheck,
  AuditEvent,
  Challenge,
  Credential,
  CredentialCheck,
  CredentialStatus,
  Decision,
  ErrorField,
  FaceStatus,
  Health,
  HolderProof,
  IssuerToken,
  PolicyInfo,
  PublicKey,
  RevocationReason,
  SignedCredential,
  StaffCard,
  Student,
  VerificationSession,
} from "./types"

export const DEFAULT_SERVICE_URL = "http://127.0.0.1:8000"
const TIMEOUT_MS = 10_000

export class ShieldApiError extends Error {
  constructor(
    /** HTTP status, or 0 when no usable reply arrived. */
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields: ErrorField[] = [],
  ) {
    super(message)
    this.name = "ShieldApiError"
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE"
  body?: unknown
  token?: string
  /** Statuses other than 2xx whose body still has the normal shape. */
  accept?: number[]
}

export interface ShieldClient {
  health(): Promise<Health>
  /** The rules in use. They can only be read. */
  policy(): Promise<PolicyInfo>
  signIn(password: string): Promise<IssuerToken>
  signOut(token: string): Promise<void>
  registerStudent(token: string, student: { reference: string; displayName: string }): Promise<Student>
  listStudents(token: string, filter?: { reference?: string; limit?: number; offset?: number }): Promise<Student[]>
  changeReference(token: string, studentId: string, reference: string): Promise<Student>
  registerPublicKey(token: string, studentId: string, publicKey: Uint8Array): Promise<PublicKey>
  listPublicKeys(token: string, studentId: string): Promise<PublicKey[]>
  faceStatus(token: string, studentId: string): Promise<FaceStatus>
  /** `photo` is a base64 JPEG or PNG. Call this only when the person has agreed. */
  enrolFace(token: string, studentId: string, photo: string): Promise<FaceStatus>
  removeFace(token: string, studentId: string): Promise<void>
  issueCredential(token: string, studentId: string, keyId: string, expiresAt: Date): Promise<Credential>
  listCredentials(token: string, studentId: string): Promise<Credential[]>
  revokeCredential(token: string, credentialId: string, reason: RevocationReason): Promise<Credential>
  credentialStatus(credentialId: string): Promise<CredentialStatus>
  /** The signed credential, for the issuer to hand to the wallet. */
  credentialDocument(token: string, credentialId: string): Promise<SignedCredential>
  checkCredential(credential: SignedCredential): Promise<CredentialCheck>
  startVerification(verifierId: string): Promise<VerificationSession>
  getVerification(sessionId: string): Promise<VerificationSession>
  issueChallenge(sessionId: string): Promise<Challenge>
  /** `proof` is null when the holder did not reply. `photo` is optional. */
  decide(
    sessionId: string,
    credential: SignedCredential,
    proof: HolderProof | null,
    photo?: string | null,
    staffCard?: StaffCard | null,
  ): Promise<Decision>
  /** Suggests an optional check. It cannot change a decision. */
  advise(sessionId: string, credential: SignedCredential, question: AdviceQuestion): Promise<Advice>
  listAuditEvents(token: string, filter?: { limit?: number; before?: number }): Promise<AuditEvent[]>
  checkAuditLog(token: string): Promise<AuditCheck>
}

function toBase64(bytes: Uint8Array): string {
  return btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join(""))
}

function query(values: Record<string, string | number | undefined>): string {
  const params = new URLSearchParams()
  for (const [name, value] of Object.entries(values)) {
    if (value !== undefined) params.set(name, String(value))
  }
  const text = params.toString()
  return text ? `?${text}` : ""
}

export function createShieldClient(
  baseUrl: string = DEFAULT_SERVICE_URL,
  fetcher: typeof fetch = (...args) => fetch(...args),
): ShieldClient {
  const base = new URL(baseUrl)
  if (base.protocol !== "http:" || !["127.0.0.1", "localhost"].includes(base.hostname)) {
    throw new Error("The SHIELD service must run on this computer")
  }

  async function send(path: string, options: RequestOptions): Promise<unknown> {
    const headers: Record<string, string> = {}
    if (options.body !== undefined) headers["Content-Type"] = "application/json"
    if (options.token !== undefined) headers.Authorization = `Bearer ${options.token}`

    let response: Response
    let text: string
    try {
      response = await fetcher(new URL(path, base).toString(), {
        method: options.method ?? "GET",
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
        cache: "no-store",
        credentials: "omit",
        redirect: "error",
        signal: AbortSignal.timeout(TIMEOUT_MS),
      })
      text = await response.text()
    } catch {
      throw new ShieldApiError(0, "service_unreachable", "The local SHIELD service did not answer. Is it running?")
    }

    let body: unknown = null
    try {
      body = text ? JSON.parse(text) : null
    } catch {
      throw new ShieldApiError(response.status, "unexpected_reply", "The service sent an unreadable reply.")
    }
    if (response.ok || options.accept?.includes(response.status)) return body

    const parsed = errorSchema.safeParse(body)
    if (!parsed.success) {
      throw new ShieldApiError(response.status, "unexpected_reply", "The service sent an unexpected error.")
    }
    const { code, message, fields } = parsed.data.error
    throw new ShieldApiError(response.status, code, message, fields)
  }

  async function call<T>(schema: z.ZodType<T>, path: string, options: RequestOptions = {}): Promise<T> {
    const parsed = schema.safeParse(await send(path, options))
    if (!parsed.success) {
      throw new ShieldApiError(0, "unexpected_reply", "The service's reply does not have the expected shape.")
    }
    return parsed.data
  }

  const id = encodeURIComponent

  return {
    health: () => call(healthSchema, "/health", { accept: [503] }),
    policy: () => call(policySchema, "/policy"),
    signIn: (password) => call(issuerTokenSchema, "/issuer/session", { method: "POST", body: { password } }),
    signOut: async (token) => {
      await send("/issuer/session", { method: "DELETE", token })
    },

    registerStudent: (token, { reference, displayName }) =>
      call(studentSchema, "/students", {
        method: "POST",
        token,
        body: { reference, display_name: displayName },
      }),
    listStudents: (token, filter = {}) => call(z.array(studentSchema), `/students${query(filter)}`, { token }),
    changeReference: (token, studentId, reference) =>
      call(studentSchema, `/students/${id(studentId)}/reference`, { method: "PUT", token, body: { reference } }),
    registerPublicKey: (token, studentId, publicKey) =>
      call(publicKeySchema, `/students/${id(studentId)}/keys`, {
        method: "POST",
        token,
        body: { algorithm: "ML-DSA-65", public_key: toBase64(publicKey) },
      }),
    listPublicKeys: (token, studentId) =>
      call(z.array(publicKeySchema), `/students/${id(studentId)}/keys`, { token }),

    faceStatus: (token, studentId) => call(faceStatusSchema, `/students/${id(studentId)}/face`, { token }),
    enrolFace: (token, studentId, photo) =>
      call(faceStatusSchema, `/students/${id(studentId)}/face`, {
        method: "PUT",
        token,
        body: { consent: true, photo },
      }),
    removeFace: async (token, studentId) => {
      await send(`/students/${id(studentId)}/face`, { method: "DELETE", token })
    },

    issueCredential: (token, studentId, keyId, expiresAt) =>
      call(credentialSchema, `/students/${id(studentId)}/credentials`, {
        method: "POST",
        token,
        body: { key_id: keyId, expires_at: expiresAt.toISOString() },
      }),
    listCredentials: (token, studentId) =>
      call(z.array(credentialSchema), `/students/${id(studentId)}/credentials`, { token }),
    revokeCredential: (token, credentialId, reason) =>
      call(credentialSchema, `/credentials/${id(credentialId)}/revocation`, {
        method: "POST",
        token,
        body: { reason },
      }),
    credentialStatus: (credentialId) => call(credentialStatusSchema, `/credentials/${id(credentialId)}/status`),
    credentialDocument: (token, credentialId) =>
      call(signedCredentialSchema, `/credentials/${id(credentialId)}/document`, { token }),
    checkCredential: ({ payload, signature }) =>
      call(credentialCheckSchema, "/credentials/check", { method: "POST", body: { payload, signature } }),

    startVerification: (verifierId) =>
      call(verificationSessionSchema, "/verification-sessions", {
        method: "POST",
        body: { verifier_id: verifierId },
      }),
    getVerification: (sessionId) => call(verificationSessionSchema, `/verification-sessions/${id(sessionId)}`),
    issueChallenge: (sessionId) =>
      call(challengeSchema, `/verification-sessions/${id(sessionId)}/challenges`, { method: "POST" }),
    decide: (sessionId, { payload, signature }, proof, photo = null, staffCard = null) =>
      call(decisionSchema, `/verification-sessions/${id(sessionId)}/decision`, {
        method: "POST",
        body: {
          credential: { payload, signature },
          holder_proof: proof && { challenge_id: proof.challengeId, signature: toBase64(proof.signature) },
          face_photo: photo,
          staff_card: staffCard,
        },
      }),
    advise: (sessionId, { payload, signature }, { strategy, visit, photoTaken, staffCard }) =>
      call(adviceSchema, `/verification-sessions/${id(sessionId)}/advice`, {
        method: "POST",
        body: {
          credential: { payload, signature },
          strategy,
          visit,
          photo_taken: photoTaken,
          staff_card: staffCard,
        },
      }),

    listAuditEvents: (token, filter = {}) =>
      call(z.array(auditEventSchema), `/audit-events${query(filter)}`, { token }),
    checkAuditLog: (token) => call(auditCheckSchema, "/audit-events/check", { token }),
  }
}
