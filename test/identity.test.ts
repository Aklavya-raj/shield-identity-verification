import { describe, it, expect } from 'vitest'
import { generateIdentity, base32Encode, crc16Hex } from '../lib/identity'
import trainingRows from './data/identity_training.json'
import { identity_pipeline as trainingVectors } from './data/training_vectors.json'

describe('identity pipeline', () => {
  it('generates the expected GSP ID', async () => {
    const res = await generateIdentity({
      aadhaarProof: 'proof123',
      dob: '1990-01-01',
      gender: 'M',
      embedding: 'embedding-bytes',
      deviceSalt: 'dev-salt',
      issuerSalt: 'iss-salt',
      nationalRootKey: 'rootkey',
      masterTimeSalt: 'master',
      epochYear: 2025,
      role: 'DLV',
      region: 'DEL',
    })

    // Expected values were computed separately with Python's hashlib, hmac and binascii.
    expect(res.civ).toBe(
      '74d8cd2399d5d0909927547d3eb98a412f5d560673dbc2af4c1e7bde3c7200f2813069dc1f8178b95023d6ab2e71fb1d46fcc2416ab1ffcff5dc3f9ef570a83b',
    )
    expect(res.h1).toBe('e487881ada6541d9813fb70f3328f9cb9c42f324e4504f019bb039fb25adf034')
    expect(res.gspId).toBe('DLV-DEL-H4PVE9WV-D8FA')
  })

  it('matches the training data, which Python produces separately', async () => {
    expect(trainingRows).toHaveLength(40)
    for (const row of trainingRows) {
      const res = await generateIdentity({
        aadhaarProof: row.aadhaar_proof,
        dob: row.dob,
        gender: row.gender,
        embedding: row.embedding,
        deviceSalt: row.device_salt,
        issuerSalt: row.issuer_salt,
        nationalRootKey: row.national_root_key,
        masterTimeSalt: row.master_time_salt,
        epochYear: row.epoch_year,
        role: row.role,
        region: row.region,
      })
      expect([res.civ, res.h1, res.h2, res.h3, res.gspId]).toEqual([row.civ, row.h1, row.h2, row.h3, row.gsp_id])
    }
    expect(trainingVectors).toHaveLength(5)
    for (const { input, expected } of trainingVectors) {
      expect((await generateIdentity(input)).gspId).toBe(expected.gspId)
    }
  })

  it('base32Encode and crc16Hex match known values', () => {
    expect(base32Encode(new Uint8Array([1, 2, 3, 4, 5]))).toBe('04106105')
    expect(crc16Hex('123456789')).toBe('29B1') // published check value for CRC-16/CCITT-FALSE
  })
})
