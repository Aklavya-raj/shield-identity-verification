// The browser's side of the experiment. Reads one JSON request per line and answers each.
import { createInterface } from "node:readline"
import { ml_kem768 } from "@noble/post-quantum/ml-kem.js"
import { openSealed, seal } from "../../lib/shield/key-establishment.ts"

const hex = (bytes) => Buffer.from(bytes).toString("hex")
const bytes = (text) => new Uint8Array(Buffer.from(text, "hex"))

for await (const line of createInterface({ input: process.stdin })) {
  const { op, key, message, sealed } = JSON.parse(line)
  let answer
  if (op === "publicKey") {
    answer = hex(ml_kem768.keygen(bytes(key)).publicKey)
  } else if (op === "seal") {
    const { kemCiphertext, nonce, ciphertext } = await seal(bytes(key), bytes(message))
    answer = [kemCiphertext, nonce, ciphertext].map(hex)
  } else {
    const [kemCiphertext, nonce, ciphertext] = sealed.map(bytes)
    const opened = await openSealed(ml_kem768.keygen(bytes(key)).secretKey, { kemCiphertext, nonce, ciphertext })
    answer = opened && hex(opened)
  }
  console.log(JSON.stringify(answer))
}
