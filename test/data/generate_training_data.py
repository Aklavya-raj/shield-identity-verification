"""
GSP Cryptography Training Data Generator
Run this in Google Colab to get clean DataFrames for each algorithm.

!pip install pysha3 is needed for SHA3 support.
"""

# ── deps ──────────────────────────────────────────────────────────────────────
import hashlib
import hmac
import struct
import json
import re
import pandas as pd
import numpy as np
from pathlib import Path


# ── SHA-256 ───────────────────────────────────────────────────────────────────

def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# ── CRC-32 (IEEE 802.3, matches TypeScript crc32Hex) ─────────────────────────

def crc32_hex(text: str) -> str:
    crc = 0xFFFFFFFF
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (0xEDB88320 ^ (c >> 1)) if (c & 1) else (c >> 1)
        table.append(c & 0xFFFFFFFF)
    for byte in text.encode():
        crc = (crc >> 8) ^ table[(crc ^ byte) & 0xFF]
    return format((crc ^ 0xFFFFFFFF) & 0xFFFFFFFF, '08x')


# ── CRC-16 CCITT-FALSE (matches TypeScript crc16Hex) ─────────────────────────

def crc16_hex(text: str) -> str:
    crc = 0xFFFF
    for byte in text.encode():
        crc ^= (byte << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return format(crc, '04X')


# ── HMAC-SHA3-256 (matches TypeScript hmacSha3Hex) ────────────────────────────

def hmac_sha3_256_hex(key: str, message: str) -> str:
    # Python 3.6+ stdlib includes sha3_256 natively — no pysha3 needed
    block_size = 136

    key_bytes = key.encode()
    msg_bytes = message.encode()

    key_padded = bytearray(block_size)
    key_padded[:min(len(key_bytes), block_size)] = key_bytes[:block_size]

    ipad = bytes([b ^ 0x36 for b in key_padded])
    opad = bytes([b ^ 0x5C for b in key_padded])

    inner = hashlib.sha3_256(ipad + msg_bytes).digest()
    outer = hashlib.sha3_256(opad + inner).hexdigest()
    return outer


# ── SHA3-512 ──────────────────────────────────────────────────────────────────

def sha3_512_hex(text: str) -> str:
    return hashlib.sha3_512(text.encode()).hexdigest()


def sha3_256_hex(text: str) -> str:
    return hashlib.sha3_256(text.encode()).hexdigest()


# ── Base32 Crockford (matches TypeScript base32Encode) ───────────────────────

BASE32_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"

def base32_encode(data: bytes) -> str:
    bits = 0
    value = 0
    output = ""
    for byte in data:
        value = (value << 8) | byte
        bits += 8
        while bits >= 5:
            bits -= 5
            output += BASE32_ALPHABET[(value >> bits) & 0x1F]
    if bits > 0:
        output += BASE32_ALPHABET[(value << (5 - bits)) & 0x1F]
    return output


# ── GSP Identity Pipeline ─────────────────────────────────────────────────────

def generate_identity(aadhaar_proof, dob, gender, embedding, device_salt,
                      issuer_salt, national_root_key, master_time_salt,
                      epoch_year, role, region):

    aadhaar_verified = bool(aadhaar_proof)

    emb_bytes  = (embedding or "").encode()
    dev_bytes  = (device_salt or "").encode()
    iss_bytes  = (issuer_salt or "").encode()
    bio_input  = emb_bytes + dev_bytes + iss_bytes
    bio_hash   = hashlib.sha3_512(bio_input).hexdigest()

    if aadhaar_verified:
        civ_input = f"{aadhaar_proof}|{dob}|{gender}|{bio_hash}|{issuer_salt}"
    else:
        civ_input = f"|{dob}|{gender}|{bio_hash}|{issuer_salt}"
    civ = hashlib.sha3_512(civ_input.encode()).hexdigest()

    root_key = national_root_key or "demo_national_root_key"
    h1 = hmac_sha3_256_hex(civ, root_key)

    time_salt_input = f"{master_time_salt or 'master_salt'}|{epoch_year}"
    time_salt = hashlib.sha3_256(time_salt_input.encode()).hexdigest()
    h2 = hmac_sha3_256_hex(h1, time_salt)

    h3 = hashlib.sha3_256(f"{h2}|{role or ''}|{region or ''}".encode()).hexdigest()

    h3_bytes     = bytes.fromhex(h3)
    entropy_bytes = h3_bytes[:5]
    entropy      = base32_encode(entropy_bytes)
    crc_input    = f"{entropy}|{role or ''}|{region or ''}"
    crc          = crc16_hex(crc_input)
    gsp_id       = f"{(role or 'UNK').upper()}-{(region or 'GEN').upper()}-{entropy}-{crc}"

    return {
        "aadhaar_verified": aadhaar_verified,
        "bio_hash":   bio_hash,
        "civ":        civ,
        "h1":         h1,
        "h2":         h2,
        "h3":         h3,
        "entropy":    entropy,
        "crc":        crc,
        "gsp_id":     gsp_id,
    }


# ── Generate datasets ─────────────────────────────────────────────────────────

def build_sha256_dataset(n=200) -> pd.DataFrame:
    samples = [
        "hello", "world", "", "GSP-GEN-A3M9KQ2R-1F4C",
        "123456789012", "aadhaar|dob|gender", "gsp_demo_key", "a|b|t",
    ]
    extras = [f"sample_{i}" for i in range(n - len(samples))]
    rows = [{"input": s, "sha256": sha256_hex(s)} for s in samples + extras]
    return pd.DataFrame(rows)


def build_crc32_dataset(n=200) -> pd.DataFrame:
    samples = ["hello", "world", "", "GSP", "DLV", "DEL", "123456789012"]
    extras = [f"text_{i}" for i in range(n - len(samples))]
    rows = [{"input": s, "crc32": crc32_hex(s)} for s in samples + extras]
    return pd.DataFrame(rows)


def build_crc16_dataset(n=200) -> pd.DataFrame:
    samples = ["ABCDE|DLV|DEL", "hello", "GSP|GEN", "00000|UNK|GEN"]
    extras = [f"entry_{i}" for i in range(n - len(samples))]
    rows = [{"input": s, "crc16": crc16_hex(s)} for s in samples + extras]
    return pd.DataFrame(rows)


def build_identity_dataset() -> pd.DataFrame:
    roles   = ["GSP", "DLV", "VTR", "ADM"]
    regions = ["DEL", "MUM", "BLR", "CHD", "NDL"]
    genders = ["M", "F"]
    rows = []
    i = 0
    for role in roles:
        for region in regions:
            for gender in genders:
                inp = {
                    "aadhaar_proof":     f"proof-{i:04d}",
                    "dob":               f"199{i % 10}-{(i % 12)+1:02d}-01",
                    "gender":            gender,
                    "embedding":         f"embed-{role}-{region}-{i}",
                    "device_salt":       f"dev-{i:04d}",
                    "issuer_salt":       f"iss-{i:04d}",
                    "national_root_key": "national-root-2025",
                    "master_time_salt":  "time-salt-gsp",
                    "epoch_year":        2025,
                    "role":              role,
                    "region":            region,
                }
                result = generate_identity(**inp)
                rows.append({**inp, **result})
                i += 1
    return pd.DataFrame(rows)


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Python 3.6+ has SHA3 in stdlib — no extra install needed

    print("\n[1/4] SHA-256 dataset")
    df_sha256 = build_sha256_dataset()
    print(df_sha256.head())
    df_sha256.to_csv("sha256_training.csv", index=False)

    print("\n[2/4] CRC-32 dataset")
    df_crc32 = build_crc32_dataset()
    print(df_crc32.head())
    df_crc32.to_csv("crc32_training.csv", index=False)

    print("\n[3/4] CRC-16 dataset")
    df_crc16 = build_crc16_dataset()
    print(df_crc16.head())
    df_crc16.to_csv("crc16_training.csv", index=False)

    print("\n[4/4] GSP Identity pipeline dataset")
    df_identity = build_identity_dataset()
    print(df_identity[["role", "region", "gender", "gsp_id", "crc"]].head(10))
    df_identity.to_csv("identity_training.csv", index=False)
    df_identity.to_json("identity_training.json", orient="records", indent=2)

    print("\nDone. Files written:")
    for f in ["sha256_training.csv", "crc32_training.csv", "crc16_training.csv",
              "identity_training.csv", "identity_training.json"]:
        print(f"  {f}")
