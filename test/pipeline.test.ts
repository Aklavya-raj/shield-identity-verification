import { describe, it, expect } from 'vitest'
import { sha256Hex } from '../lib/crypto'
import { createPageSecrets, inputReference, pageSecrets } from '../lib/page-secrets'
import { runPipelineSteps } from '../lib/pipeline'

describe('pipeline helper', () => {
  it('returns simulated outputs when useRealCrypto=false', async () => {
    const res = await runPipelineSteps({ input: 'x' }, false)
    expect(res.input).toBeDefined()
    expect(res.civ).toBeDefined()
  })

  it('returns real-length outputs when useRealCrypto=true', async () => {
    const sample = { inputType: 'aadhaar', value: '123456789012', timestamp: new Date().toISOString(), biometricHash: 'a1b2c3' }
    const res = await runPipelineSteps(sample, true)
    expect(res.input?.value).toHaveLength(64)
    expect(res.civ?.value).toHaveLength(64)
    expect(res.hmac?.value).toHaveLength(64)
    expect(res.checksum?.value).toHaveLength(8)
    expect(res.output?.value).toHaveLength(64)
    // ensure metadata keys exist
    expect(res.input?.timestamp).toBeTruthy()
    expect(res.civ?.provenance).toBeTruthy()
  })

  it('gives the expected values for fixed secrets', async () => {
    // Expected values were computed separately with Python's hashlib, hmac and zlib.
    const secrets = { ...createPageSecrets(), inputKey: new Uint8Array(32).fill(1), pipelineKey: new Uint8Array(32).fill(7) }
    const hash = inputReference('phone', '9876543210', secrets.inputKey)
    const res = await runPipelineSteps(
      { hash, biometricHash: 'a1b2c3', timestamp: '2026-12-29T00:00:00.000Z' }, true, false, secrets,
    )
    expect(res.input?.value).toBe('b2f48a2bdaf88cfaad55ff61e9c2894575bd74bfeb52998f49fe8782a825ec8f')
    expect(res.civ?.value).toBe('3b8910a1c14af5fbe14ab60d8fdaafb6941d4bda0eb8cba296578e05e32ff8e2')
    expect(res.hmac?.value).toBe('5d4c8e6b2e1298e101dcf9151dd00961d4e1819a89c0328e85debb357e6d461d')
    expect(res.checksum?.value).toBe('6c6b1f86')
    expect(res.output?.value).toBe('bc22f9dce239a65d93cbc2ad16e66ab4d3fdf98f1ccf5a157df43c0850d97711')
  })
})

describe('secrets kept in the page (D2, D7, D16)', () => {
  const person = (value: string, biometricHash?: string) => ({
    hash: inputReference('aadhaar', value), biometricHash, role: 'GSP', region: 'DEL',
  })
  const gspId = async (data: ReturnType<typeof person>, secrets = pageSecrets()) =>
    (await runPipelineSteps(data, true, true, secrets)).output?.value

  it('gives different people different 7-layer IDs, and the same person the same one', async () => {
    const [a, b] = [person('999941057058'), person('999941057057')]
    expect(await gspId(a)).toMatch(/^GSP-DEL-[0-9A-Z]{8}-[0-9A-F]{4}$/)
    expect(await gspId(a)).toBe(await gspId(a))
    expect(await gspId(a)).not.toBe(await gspId(b))
    expect(await gspId({ ...a, biometricHash: 'photo' })).not.toBe(await gspId(a))
  })

  it('cannot be recomputed from the exported data without the secrets', async () => {
    const data = { ...person('999941057058', 'photo'), timestamp: '2026-12-29T00:00:00.000Z' }
    for (const identityMode of [false, true]) {
      const ours = await runPipelineSteps(data, true, identityMode)
      const theirs = await runPipelineSteps(data, true, identityMode, createPageSecrets())
      expect(theirs.hmac?.value).not.toBe(ours.hmac?.value)
      expect(theirs.output?.value).not.toBe(ours.output?.value)
    }
  })

  it('replaces the input with a reference that a list of guesses cannot match', async () => {
    const reference = inputReference('aadhaar', '999941057058')
    expect(reference).toBe(inputReference('aadhaar', '999941057058'))
    expect(reference).not.toBe(await sha256Hex('999941057058'))
    expect(reference).not.toBe(inputReference('aadhaar', '999941057058', createPageSecrets().inputKey))
    expect(reference).not.toBe(inputReference('phone', '999941057058'))
  })

  it('keeps the secrets out of the outputs', async () => {
    const outputs = [false, true].map((mode) => runPipelineSteps(person('999941057058', 'photo'), true, mode))
    const exported = JSON.stringify(await Promise.all(outputs))
    for (const secret of Object.values(pageSecrets())) {
      expect(exported).not.toContain(typeof secret === 'string' ? secret : Buffer.from(secret).toString('hex'))
    }
  })
})
