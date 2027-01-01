import { createHash } from "node:crypto"
import { describe, expect, it, vi } from "vitest"
import { createShieldClient, ShieldApiError } from "../lib/shield/api/client"
import { createWallet, parsePresented, readFields } from "../lib/shield/wallet"

const STUDENT = {
  id: "stu_1",
  reference: "DEMO-0001",
  display_name: "Asha Example",
  created_at: "2026-12-28T09:00:00Z",
  updated_at: "2026-12-28T09:00:00Z",
}

function replyWith(status: number, body: unknown) {
  const text = typeof body === "string" ? body : JSON.stringify(body)
  const fetcher = vi.fn<Parameters<typeof fetch>, ReturnType<typeof fetch>>(
    async () => new Response(status === 204 ? null : text, { status }),
  )
  return { client: createShieldClient(undefined, fetcher), fetcher }
}

async function failure(promise: Promise<unknown>): Promise<ShieldApiError> {
  const error = await promise.then(
    () => null,
    (reason: unknown) => reason,
  )
  expect(error).toBeInstanceOf(ShieldApiError)
  return error as ShieldApiError
}

describe("createShieldClient", () => {
  it("refuses any address outside this computer", () => {
    for (const url of ["https://example.com", "http://192.168.1.5:8000", "http://127.0.0.1.example.com"]) {
      expect(() => createShieldClient(url)).toThrow("must run on this computer")
    }
  })

  it("sends the sign-in token and the expected body", async () => {
    const { client, fetcher } = replyWith(201, STUDENT)
    const student = await client.registerStudent("secret", { reference: "DEMO-0001", displayName: "Asha Example" })
    expect(student).toEqual(STUDENT)
    const [url, options] = fetcher.mock.calls[0]
    expect(url).toBe("http://127.0.0.1:8000/students")
    expect(options).toMatchObject({
      method: "POST",
      cache: "no-store",
      headers: { Authorization: "Bearer secret", "Content-Type": "application/json" },
    })
    expect(JSON.parse(String(options?.body))).toEqual({ reference: "DEMO-0001", display_name: "Asha Example" })
  })

  it("passes on the service's error code and fields", async () => {
    const fields = [{ field: "body.reference", message: "Wrong format" }]
    const { client } = replyWith(422, { error: { code: "invalid_request", message: "Not valid.", fields } })
    const error = await failure(client.listStudents("secret"))
    expect(error).toMatchObject({ status: 422, code: "invalid_request", message: "Not valid.", fields })
  })

  it("rejects a reply that does not have the expected shape", async () => {
    const { client } = replyWith(200, { id: "crd_1", state: "probably fine", checked_at: STUDENT.created_at })
    expect((await failure(client.credentialStatus("crd_1"))).code).toBe("unexpected_reply")
    expect((await failure(replyWith(502, "<html>").client.health())).code).toBe("unexpected_reply")
  })

  it("reports a service that is not running", async () => {
    const client = createShieldClient(undefined, async () => {
      throw new TypeError("fetch failed")
    })
    expect(await failure(client.health())).toMatchObject({ status: 0, code: "service_unreachable" })
  })

  it("reads the health details even when the service is not ready", async () => {
    const health = { status: "not_ready", database: "needs_migration", issuer_configured: false, version: "0.2.0" }
    expect(await replyWith(503, health).client.health()).toEqual(health)
  })

  it("accepts an empty reply when signing out", async () => {
    await expect(replyWith(204, "").client.signOut("secret")).resolves.toBeUndefined()
  })
})

describe("wallet", () => {
  it("keeps a fresh key whose fingerprint is the SHA-256 of the public half", async () => {
    const [first, second] = [await createWallet(), await createWallet()]
    expect(first.fingerprint).toBe(createHash("sha256").update(first.publicKey).digest("hex"))
    expect(first.fingerprint).not.toBe(second.fingerprint)
    expect(first.credential).toBeNull()
  })

  it("sends the signed text exactly as given and nothing from the wallet", async () => {
    const payload = '{"credential_id":"crd_1"} '
    const { client, fetcher } = replyWith(200, {
      valid: false,
      reason: "credential_malformed",
      checks: [{ name: "format", passed: false }],
      credential_id: null,
      checked_at: STUDENT.created_at,
    })
    const held = { payload, signature: "AAAA", secretKey: "must not be sent" }
    expect((await client.checkCredential(held)).valid).toBe(false)
    expect(JSON.parse(String(fetcher.mock.calls[0][1]?.body))).toEqual({ payload, signature: "AAAA" })
  })

  it("sends a face photo with the consent it was given under, and with a decision only when there is one", async () => {
    const { client, fetcher } = replyWith(200, { enrolled: true, enrolled_at: STUDENT.created_at })
    expect((await client.enrolFace("secret", "stu_1", "cGhvdG8=")).enrolled).toBe(true)
    const [url, request] = fetcher.mock.calls[0]
    expect([String(url), request?.method]).toEqual(["http://127.0.0.1:8000/students/stu_1/face", "PUT"])
    expect(JSON.parse(String(request?.body))).toEqual({ consent: true, photo: "cGhvdG8=" })

    await failure(client.decide("ses_1", { payload: "{}", signature: "AAAA" }, null, "cGhvdG8="))
    expect(JSON.parse(String(fetcher.mock.calls[1][1]?.body)).face_photo).toBe("cGhvdG8=")
  })

  it("does not show a decision that leaves out the face result", async () => {
    const decision = {
      id: "dec_1",
      session_id: "ses_1",
      credential_id: null,
      result: "GRANT",
      reason: "all_checks_passed",
      policy_version: "records_desk-2.5e676d64",
      checks: { face_match: "missing" },
      decided_at: STUDENT.created_at,
    }
    const decide = (body: object) =>
      replyWith(201, body).client.decide("ses_1", { payload: "{}", signature: "AAAA" }, null)
    expect((await failure(decide(decision))).code).toBe("unexpected_reply")
    expect((await decide({ ...decision, face_result: "no_photo" })).face_result).toBe("no_photo")
  })

  it("asks for advice with only what is known, and refuses a reply without the policy's result", async () => {
    const advice = {
      session_id: "ses_1", strategy: "information_gain", permitted: ["staff_card_check"], unavailable: [],
      ranking: [], recommended: null, reason: "No extra check.", attack_estimate: 0.05, ask_from: 0.08,
      low_confidence: false, policy_reason_now: "holder_proof_missing", policy_version: "records_desk-1",
    }
    const question = { strategy: "information_gain", visit: {}, photoTaken: true, staffCard: null } as const
    const held = { payload: "{}", signature: "AAAA", secretKey: "must not be sent" }
    const { client, fetcher } = replyWith(200, { ...advice, policy_result_now: "REVIEW" })
    expect((await client.advise("ses_1", held, question)).recommended).toBeNull()
    expect(JSON.parse(String(fetcher.mock.calls[0][1]?.body))).toEqual({
      credential: { payload: "{}", signature: "AAAA" },
      strategy: "information_gain", visit: {}, photo_taken: true, staff_card: null,
    })
    expect((await failure(replyWith(200, advice).client.advise("ses_1", held, question))).code).toBe("unexpected_reply")
  })

  it("reads presented text without trusting its shape", () => {
    expect(parsePresented('{"payload":"x","signature":"y"}')).toEqual({ payload: "x", signature: "y" })
    for (const text of ["", "null", "[]", '{"payload":1,"signature":"y"}', "{broken"]) expect(parsePresented(text)).toBeNull()
    expect(readFields({ payload: "not json", signature: "" })).toBeNull()
  })
})
