# Key establishment with ML-KEM-768

**Question:** can two independent libraries agree on a secret with ML-KEM-768 and use it to exchange an encrypted message, and is every changed message refused?

**Answer:** yes, in every direction tested. This is a separate experiment. No SHIELD credential, decision or saved record depends on it.

## Method

1. The recipient makes an ML-KEM-768 key pair and gives out the public key.
2. The sender creates a 32-byte secret for that key (encapsulation). A 1,088-byte ciphertext carries it to the recipient.
3. Both sides derive an AES-256-GCM key from the secret with HKDF-SHA-256. The label `SHIELD key establishment 1` and a SHA-256 of the ciphertext and public key go into the derivation, so the key belongs to that one exchange.
4. The message is encrypted with a random 12-byte nonce.

| Side | Code | Library |
|---|---|---|
| Browser | `lib/shield/key-establishment.ts` | `@noble/post-quantum`, Web Crypto |
| Service language | `channel.py` | `cryptography` |

In each round, a new key pair is made and one message is sent. The recipient is then given the same message with one random bit changed in each of its three parts, and a different recipient tries to open the original. Message sizes were 0, 1, 32, 1,000 and 7,300 bytes, the last about the size of a signed credential.

## Result: 29 December 2026

200 rounds per row, on the M1 with Node.js 26.1.0 and Python 3.14.7. The raw counts are in `results.json`.

| Sender to recipient | Opened correctly | Changed ciphertexts, nonces and messages refused | Wrong recipient refused |
|---|---|---|---|
| Python to Python | 200 of 200 | 600 of 600 | 200 of 200 |
| Python to TypeScript | 200 of 200 | 600 of 600 | 200 of 200 |
| TypeScript to Python | 200 of 200 | 600 of 600 | 200 of 200 |
| TypeScript to TypeScript | 200 of 200 | 600 of 600 | 200 of 200 |

The published ML-KEM-768 vectors also pass: NIST key generation and public key checks in both languages, NIST encapsulation and decapsulation in TypeScript, and 49 difficult Wycheproof cases in both. Python's library cannot take a chosen secret or an expanded private key, so the two NIST sets that need them ran in TypeScript only.

## What it shows

- **ML-KEM never reports a changed ciphertext of the right length.** It returns a different secret instead, as FIPS 203 specifies. AES-GCM is what refuses the message, so the secret should never be used without such a check.
- **The overhead is 1,116 bytes per message:** 1,088 for the ciphertext, 12 for the nonce and 16 for the AES-GCM tag.

## Limits

- **It does not show who sent the message.** Anyone with the public key can send one. Someone who swaps the public key can read the messages, so the key must arrive by a trusted route.
- If a recipient's private key leaks, its earlier messages can be read.
- TypeScript ran in Node.js here. The PQC tab ran the same code in Chrome.
- Random bit changes are a test, not a proof of security. Speed was not measured; that is Phase 10.

## Run it again

From the project folder, about a minute or less. It overwrites `results.json`.

```bash
backend/.venv/bin/python -m research.key_establishment.experiment
```

On screen: **PQC Layer**, then **ML-KEM-768**, step 4.
