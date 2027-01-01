// The wallet's and the desk's side: signing in JavaScript, and whole sessions over HTTP.
// Reads one JSON job, prints one JSON row per trial. There are no pauses for people here.
import { createHash, randomBytes } from "node:crypto"
import { text } from "node:stream/consumers"
import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js"
import { openSealed, seal } from "../../lib/shield/key-establishment.ts"
import { ml_kem768 } from "@noble/post-quantum/ml-kem.js"

const { base, password, stage, photos, warmUp, trials, messageSizes } = JSON.parse(await text(process.stdin))
const CONTEXT = new TextEncoder().encode("SHIELD holder proof 1")
const row = (operation, size, trial, ms, ok) =>
  console.log(JSON.stringify({ operation, size, trial, warm_up: trial < warmUp, ms, ok }))

let token
async function call(method, path, body) {
  const headers = { "Content-Type": "application/json", ...(token && { Authorization: `Bearer ${token}` }) }
  const reply = await fetch(base + path, { method, headers, body: body && JSON.stringify(body) })
  const content = await reply.text()
  return { status: reply.status, body: content ? JSON.parse(content) : null }
}
async function must(...request) {
  const reply = await call(...request)
  if (reply.status >= 300) throw new Error(`${request[1]}: ${JSON.stringify(reply.body)}`)
  return reply.body
}

const { publicKey, secretKey } = ml_dsa65.keygen()
token = (await must("POST", "/issuer/session", { password })).token
const reference = `DEMO-B${randomBytes(4).toString("hex").toUpperCase()}`
const student = (await must("POST", "/students", { reference, display_name: "Made Up" })).id
const key = await must("POST", `/students/${student}/keys`, {
  algorithm: "ML-DSA-65", public_key: Buffer.from(publicKey).toString("base64"),
})
const expires = new Date(Date.now() + 30 * 86_400_000).toISOString()
const issued = await must("POST", `/students/${student}/credentials`, { key_id: key.id, expires_at: expires })
const credential = await must("GET", `/credentials/${issued.id}/document`)

// The same text as lib/shield/holder-proof.ts. The service refuses it if it differs.
function sign(challenge) {
  const fields = {
    challenge_id: challenge.id,
    credential_id: JSON.parse(credential.payload).credential_id,
    credential_sha256: createHash("sha256").update(credential.payload).digest("hex"),
    format: "SHIELD-holder-proof-1",
    nonce: challenge.nonce,
    purpose: challenge.purpose,
    session_id: challenge.session_id,
    verifier_id: challenge.verifier_id,
  }
  const signature = ml_dsa65.sign(new TextEncoder().encode(JSON.stringify(fields)), secretKey, { context: CONTEXT })
  return { challenge_id: challenge.id, signature: Buffer.from(signature).toString("base64") }
}

async function session(name, size, trial, photo, withAdvice) {
  const at = [performance.now()]
  const mark = () => at.push(performance.now())
  const started = await call("POST", "/verification-sessions", { verifier_id: "records-desk-1" }); mark()
  const path = `/verification-sessions/${started.body.id}`
  const challenge = (await call("POST", `${path}/challenges`)).body; mark()
  const advice = withAdvice && (await call("POST", `${path}/advice`, { credential, visit: {} })); mark()
  const holder_proof = sign(challenge); mark()
  const decision = await call("POST", `${path}/decision`, { credential, holder_proof, face_photo: photo }); mark()
  const good = decision.body.result === "GRANT" && (!photo || decision.body.face_result === "match")
  const ok = good && (!withAdvice || advice.status === 200)
  const step = (i) => at[i + 1] - at[i]
  if (name === "session") {
    row("request_start_session", 0, trial, step(0), started.status === 201)
    row("request_challenge", 0, trial, step(1), Boolean(challenge.nonce))
    row("wallet_signing_js", 0, trial, step(3), good)
    row("request_decision", 0, trial, step(4), good)
  }
  if (withAdvice) row("request_advice", 0, trial, step(2), advice.status === 200)
  if (photo) row("request_decision_with_photo", size, trial, step(4), good)
  row(name, size, trial, at.at(-1) - at[0], ok)
}

if (stage === "plain") {
  for (let trial = 0; trial < warmUp + trials; trial++) {
    await session("session", 0, trial, null, false)
    await session("session_with_advice", 0, trial, null, true)
  }
  for (const size of messageSizes) {
    const message = new Uint8Array(randomBytes(size))
    const recipient = ml_kem768.keygen()
    for (let trial = 0; trial < warmUp + trials; trial++) {
      let start = performance.now()
      const sealed = await seal(recipient.publicKey, message)
      row("key_seal_js", size, trial, performance.now() - start, true)
      start = performance.now()
      const opened = await openSealed(recipient.secretKey, sealed)
      row("key_open_js", size, trial, performance.now() - start, Buffer.from(opened ?? []).equals(message))
    }
  }
} else {
  await must("PUT", `/students/${student}/face`, { consent: true, photo: photos.enrol })
  for (let trial = 0; trial < warmUp + trials; trial++)
    for (const { side, picture } of photos.compare) await session("session_with_photo", side, trial, picture, false)
}
console.log(JSON.stringify({ credential, memory_mb: process.memoryUsage().rss / 2 ** 20 }))
