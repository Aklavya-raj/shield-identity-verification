# SHIELD diagrams

**Status:** 1 January 2027. The pictures in `docs/diagrams/` are made from the text on this page, for use in the report and slides.

| Diagram | Picture |
|---|---|
| System architecture | [architecture.svg](diagrams/architecture.svg) |
| Methodology | [methodology.svg](diagrams/methodology.svg) |
| Database schema | [database.svg](diagrams/database.svg) |
| One verification, step by step | [verification.svg](diagrams/verification.svg) |

## System architecture

Solid arrows carry data. The dotted arrow is advice, which never decides. Everything is on one computer.

```mermaid
flowchart TB
  subgraph page["Browser page, Next.js, localhost:3000"]
    IS["Issuer screen"]
    WA["Student wallet<br/>holder's private key, in page memory only"]
    VE["Verifier screen"]
  end
  subgraph service["Local service, FastAPI, 127.0.0.1:8000"]
    SG["Issuer signing<br/>ML-DSA-65"]
    CH["Credential checks<br/>and holder proof"]
    FA["Optional face check<br/>YuNet and SFace"]
    PO["Policy engine<br/>rules proved by Z3 at start-up"]
    AD["Ranking of optional checks"]
  end
  subgraph disk["Files on this computer, never in Git"]
    DB[("SQLite register<br/>and audit log")]
    IK["Issuer's private key<br/>encrypted with the password"]
    TK["Trusted issuer's public key<br/>installed in advance"]
  end
  IS -->|"student, public key, expiry"| SG
  IK --> SG
  SG -->|"signed credential"| WA
  WA -->|"about 13 QR codes"| VE
  VE -->|"fresh request"| WA
  WA -->|"signed reply"| VE
  VE -->|"credential, reply, optional photo and card result"| CH
  TK --> CH
  CH --> PO
  FA --> PO
  PO -->|"permitted checks"| AD
  AD -.->|"advice only"| VE
  PO -->|"GRANT, DENY or REVIEW"| VE
  SG --> DB
  CH <--> DB
  PO --> DB
```

The photo goes to the face check with the credential. It is compared and not stored.

## Methodology

```mermaid
flowchart TB
  A["1 Review the minor project<br/>19 defects found"] --> B["2 Identity register<br/>SQLite, expiry, revocation"]
  B --> C["3 Signed credentials<br/>and ML-KEM-768 experiment"]
  C --> D["4 Fresh request<br/>and holder's proof"]
  D --> E["5 Policy language<br/>proved with Z3"]
  B --> F["6 Face comparison<br/>on rendered faces"]
  D --> G["7 Simulated sessions<br/>from real login patterns"]
  F --> H["8 Risk models against<br/>a two-sign rule"]
  G --> H
  E --> I["9 Ranking of<br/>permitted checks"]
  H --> I
  C --> J["10 Measured<br/>computing times"]
  I --> K["11 QR codes<br/>and screens"]
  J --> K
  K --> L["12 Plan frozen, then four strategies<br/>compared on held-out sessions"]
  L --> M["13 Review, documents<br/>and demonstration"]
```

Thresholds were always chosen on calibration or validation people. Held-out people were used only to measure. Phase 8 used its test people five times, so Phase 12 took new ones.

## Database schema

Nine tables, as in `backend/database/models.py`. A test compares this diagram with the code.

```mermaid
erDiagram
  students ||--o{ holder_keys : registers
  students ||--o| face_templates : "may enrol"
  students ||--o{ credentials : receives
  holder_keys ||--o{ credentials : "is linked to"
  verification_sessions ||--o{ challenges : sends
  verification_sessions ||--o| decisions : "ends with"
  credentials |o--o{ decisions : "is judged in"
  students {
    string id PK "stu_ and 32 hex digits"
    string reference UK "DEMO-..., a label"
    string display_name "made up"
    datetime created_at
    datetime updated_at
  }
  holder_keys {
    string id PK
    string student_id FK
    string algorithm "ML-DSA-65"
    bytes public_key UK "1952 bytes"
    string fingerprint UK "SHA-256"
    datetime created_at
  }
  face_templates {
    string student_id PK, FK
    bytes nonce
    bytes sealed "encrypted, no picture"
    datetime enrolled_at
  }
  credentials {
    string id PK
    string student_id FK
    string key_id FK
    int version "counts up per student"
    datetime issued_at
    datetime expires_at
    datetime revoked_at "empty if not revoked"
    string revocation_reason
    text signed_payload
    bytes signature "3309 bytes"
  }
  verification_sessions {
    string id PK
    string verifier_id
    string purpose "records_desk"
    datetime created_at
    datetime expires_at "10 minutes"
  }
  challenges {
    string id PK
    string session_id FK
    string nonce UK
    datetime created_at
    datetime expires_at "60 seconds"
    datetime consumed_at "used once"
  }
  decisions {
    string id PK
    string session_id FK, UK "one per session"
    string credential_id FK "empty if unknown"
    string result "GRANT, DENY or REVIEW"
    string reason
    string policy_version
    json checks "outcome of each check"
    string face_result "never a score"
    datetime decided_at
  }
  audit_events {
    int sequence PK
    datetime occurred_at
    string action
    string result
    string reason
    string subject_id "random ID only"
    string previous_hash
    string hash UK "links the entries"
  }
  issuer_account {
    int id PK "always 1"
    bytes password_salt
    bytes password_hash "scrypt"
  }
```

`audit_events` and `issuer_account` have no links to other tables. The log stores random IDs as text, so it stays complete by itself.

## One verification, step by step

```mermaid
sequenceDiagram
  participant W as Student wallet
  participant V as Verifier screen
  participant S as Local service
  W->>V: Signed credential, as QR codes
  V->>S: Check the credential
  S-->>V: Valid, but the holder is not proven
  V->>S: Start a session and ask for a challenge
  S-->>V: Fresh request, good for 60 seconds
  V->>W: Who is asking, and why
  opt Optional check, suggested by the ranking
    V->>V: Photo or university card
  end
  W->>V: Signature with the holder's key
  V->>S: Credential, signature and optional results
  S->>S: Use up the request, check everything, apply the policy
  S-->>V: GRANT, DENY or REVIEW, with the reason
```
