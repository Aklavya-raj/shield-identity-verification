import { sha256Hex, hmacSha3Hex, crc32Hex, generateCIVHex } from "./crypto"
import { generateIdentity } from './identity'
import { inputReference, pageSecrets, type PageSecrets } from "./page-secrets"
import type { PipelineOutputs, ProvenanceSource, StageId, StageOutput } from "./types"

export const STAGES: { id: StageId; name: string }[] = [
  { id: "input", name: "Input Processing" },
  { id: "civ", name: "CIV Generation" },
  { id: "hmac", name: "HMAC-SHA3" },
  { id: "checksum", name: "CRC Checksum" },
  { id: "output", name: "GSP ID Output" },
]

/** Input accepted by the pipeline: GSP data plus optional identity-flow fields. */
export interface PipelineInput {
  hash?: string
  biometricHash?: string
  timestamp?: string
  aadhaarProof?: string | null
  dob?: string | null
  gender?: string | null
  embedding?: string | Uint8Array | null
  deviceSalt?: string | null
  issuerSalt?: string | null
  nationalRootKey?: string | null
  masterTimeSalt?: string | null
  epochYear?: number | null
  role?: string | null
  region?: string | null
}

export async function runPipelineSteps(
  rawData: PipelineInput | Record<string, unknown> | null | undefined,
  useRealCrypto = false,
  useIdentityFlow = false,
  secrets: PageSecrets = pageSecrets(),
): Promise<PipelineOutputs> {
  const outputs: PipelineOutputs = {}

  if (!rawData) return outputs
  const data = rawData as PipelineInput

  const mk = (value: string, source: ProvenanceSource = "simulated", detail: string | null = null): StageOutput => ({
    value,
    timestamp: new Date().toISOString(),
    provenance: { source, detail },
  })

  if (!useRealCrypto) {
    for (let i = 0; i < STAGES.length; i++) {
      outputs[STAGES[i].id] = mk(`SIM-${STAGES[i].id}-${Math.random().toString(36).substring(2, 10).toUpperCase()}`, "simulated")
    }
    return outputs
  }

  const inputVal = data.hash || inputReference("pipeline", JSON.stringify(data), secrets.inputKey)
  const inputDetail = "hmac-sha3 of the input, with a random key kept in this page"

  if (useIdentityFlow) {
    // No real Aadhaar proof or face embedding exists here, so the input reference and
    // the photo's hash stand in for them. Without them every person gets the same ID.
    const id = await generateIdentity({
      aadhaarProof: data.aadhaarProof || inputVal,
      dob: data.dob || null,
      gender: data.gender || null,
      embedding: data.embedding || data.biometricHash || null,
      deviceSalt: data.deviceSalt || secrets.deviceSalt,
      issuerSalt: data.issuerSalt || secrets.issuerSalt,
      nationalRootKey: data.nationalRootKey || secrets.nationalRootKey,
      masterTimeSalt: data.masterTimeSalt || secrets.masterTimeSalt,
      epochYear: data.epochYear || null,
      role: data.role || 'GSP',
      region: data.region || 'GEN',
    })

    outputs.input = mk(inputVal, 'derived', inputDetail)
    outputs.civ = mk(id.civ, 'derived', 'sha3-512 civ')
    outputs.hmac = mk(id.h1, 'derived', 'hmac-sha3 with national root')
    outputs.checksum = mk(id.crc, 'derived', 'crc16 of entropy|role|region')
    outputs.output = mk(id.gspId, 'derived', 'GSP-ID final')

    return outputs
  }

  outputs.input = mk(inputVal, "derived", inputDetail)

  const civVal = await generateCIVHex({ inputHash: inputVal, biometricHash: data.biometricHash, timestamp: data.timestamp })
  outputs.civ = mk(civVal, "derived", "generateCIVHex(inputHash|biometricHash|timestamp)")

  const hmacVal = hmacSha3Hex(secrets.pipelineKey, civVal)
  outputs.hmac = mk(hmacVal, "derived", "hmac-sha3(key=random page key, msg=civ)")

  const checksumVal = crc32Hex((civVal || "") + (hmacVal || ""))
  outputs.checksum = mk(checksumVal, "derived", "crc32 of civ+hmac")

  const outVal = await sha256Hex((civVal || "") + (hmacVal || "") + (checksumVal || ""))
  outputs.output = mk(outVal, "derived", "sha256(civ+hmac+checksum)")

  return outputs
}

export default {
  runPipelineSteps,
  STAGES,
}
