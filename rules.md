# 📐 Engineering Rules — GSP Security Platform

> These rules govern code style, architecture decisions, cryptographic standards, and contributor expectations.  
> **v1.1 — Updated 2026-09-22 to include PQC rules (Section 12).**  
> All contributors MUST read and follow these rules before making changes.

---

## 1. General Principles

- **Client-side only**: Never introduce server-side processing of identity data. All cryptographic operations MUST run in the browser.
- **Security first**: When in doubt between convenience and security, choose security.
- **Clarity over cleverness**: Code must be readable and auditable. Cryptographic code especially must be self-documenting.
- **No silent failures**: Every cryptographic or validation step must produce a clear success or failure signal exposed to the UI.

---

## 2. TypeScript Rules

- **Strict mode is mandatory**: `tsconfig.json` MUST keep `"strict": true`. Never disable strict checks.
- **No `any`**: Avoid `any` types. Use proper generics, union types, or `unknown` with type narrowing.
- **Explicit return types**: All exported functions MUST have explicit return types.
- **Interface over type alias** for object shapes; use `type` only for unions, intersections, or utility types.
- **Async/await**: Use `async/await` over raw Promises. Never leave unhandled promise rejections.

```typescript
// ✅ Correct
export async function sha256Hex(input: string | Uint8Array): Promise<string> { … }

// ❌ Wrong
export const sha256Hex = (input) => { … }
```

---

## 3. React & Component Rules

- **Function components only**: No class components.
- **Props interfaces**: Define a `Props` interface for every component. Do not use inline object types for props.
- **No prop drilling beyond 2 levels**: If state needs to go deeper, lift it to `page.tsx` and pass via props to direct children.
- **Single responsibility**: Each component in `components/gsp/` handles exactly one feature (e.g., `BiometricCapture` handles camera + hash only).
- **Animations via Framer Motion**: Do not use CSS `animation` keyframes directly for interactive transitions. Use `framer-motion`.
- **No inline styles**: All styling via Tailwind utility classes or CSS variables.

```tsx
// ✅ Correct
interface BiometricCaptureProps {
  onCapture: (hash: string, photoUrl: string) => void;
}
export function BiometricCapture({ onCapture }: BiometricCaptureProps) { … }

// ❌ Wrong
export function BiometricCapture(props: any) { … }
```

---

## 4. Cryptographic Rules

- **Web Crypto API for SHA-256**: Always use `crypto.subtle.digest('SHA-256', …)` — never a userland SHA-256 implementation.
- **js-sha3 for SHA3, @noble/hashes for HMAC-SHA3**: Use the `js-sha3` library for SHA3-256 and SHA3-512, and `@noble/hashes` for HMAC-SHA3. Do not hand-roll SHA3 or HMAC.
- **No MD5, SHA-1**: These are forbidden for any identity-related hash.
- **Hex encoding**: All hashes MUST be returned as lowercase hex strings.
- **Simulated vs Real mode**: Simulated outputs MUST be visually labeled `SIM`. Real outputs MUST be labeled `REAL`. The distinction must never be ambiguous.
- **Demo salts**: The strings `demo_national_root_key` and `master_salt` are placeholders. Any real deployment MUST replace these with cryptographically secure random values of appropriate length.
- **No hardcoded secrets**: No keys or salts may appear in committed code except clearly documented demo values.

```typescript
// ✅ Correct
const hashBuffer = await crypto.subtle.digest('SHA-256', encoder.encode(input));

// ❌ Wrong — userland SHA-256
function sha256(str: string) { /* manual implementation */ }
```

---

## 5. Library & Dependency Rules

- **Prefer native browser APIs**: Web Crypto API over any npm cryptography library for SHA-256.
- **Audit new dependencies**: Any new npm package must be reviewed for: bundle size impact, security advisories, active maintenance.
- **No lodash**: Use native array/object methods. Lodash is banned to keep the bundle lean.
- **jsPDF is export-only**: `jspdf` is only imported inside `mentor-report.tsx`. Never import it globally.
- **qrcode.react is QR-only**: Only used in `qr-generator.tsx` and `id-card.tsx`.

---

## 6. State Management Rules

- **Single source of truth**: `gspData` in `app/page.tsx` is the canonical state. Components receive it via props.
- **Immutable updates**: Always use spread syntax or `Object.assign` to update `gspData`. Never mutate state directly.
- **Audit log is append-only**: `gspData.auditEvents` MUST only grow. Never remove or modify existing events.
- **No external state libraries**: Redux, Zustand, Jotai, etc. are forbidden. The app state is small enough for `useState` + prop drilling.

```typescript
// ✅ Correct — immutable update
setGspData(prev => ({ ...prev, inputHash: newHash }));

// ❌ Wrong — mutation
gspData.inputHash = newHash;
```

---

## 7. Audit Trail Rules

- Every significant user action MUST append an event to `gspData.auditEvents`.
- Event types MUST be one of: `INPUT_VALIDATION`, `BIOMETRIC_CAPTURE`, `ENCRYPTION_STAGE`, `QR_GENERATION`, `EXPORT`, `VERIFICATION`.
- Each event MUST include: `{ type, timestamp: new Date().toISOString(), status: 'success' | 'failure', message: string }`.
- `window.__GSP_AUDIT__` MUST be kept in sync with `gspData.auditEvents` at all times.

---

## 8. Testing Rules

- **All lib functions must be unit tested**: Every function in `lib/` must have at least one test in `test/`.
- **Test determinism**: Cryptographic tests must use fixed, known inputs and assert against known correct outputs.
- **No network in tests**: Tests must not make HTTP requests. Mock any external dependencies.
- **Coverage threshold**: Aim for > 80% line coverage on `lib/` files.
- **Vitest only**: Do not use Jest, Mocha, or any other test runner.

```typescript
// ✅ Correct — deterministic test
it('produces correct CRC32 for known input', () => {
  expect(crc32Hex('hello')).toBe('3610a686');
});
```

---

## 9. Accessibility Rules

- All `<button>` elements MUST have a visible label or an `aria-label`.
- Color MUST NOT be the only indicator of status (add text labels alongside color coding).
- All form inputs MUST have associated `<label>` elements.
- Focus management: after modals open, focus must move to the first interactive element inside.

---

## 10. Git & Commit Rules

- **Commit message format**: `<type>(<scope>): <short description>`  
  - Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `style`  
  - Example: `feat(pipeline): add 7-layer identity mode toggle`
- **No force push to main**: Only rebase/merge via PR.
- **No committing secrets**: Pre-commit checks must catch any hardcoded keys.
- **Keep commits atomic**: One logical change per commit.

---

## 11. Documentation Rules

- **All exported functions must have JSDoc**: Include `@param`, `@returns`, and `@example` for all public functions in `lib/`.
- **Update `prd.md`** when adding new functional requirements.
- **Update `architecture.md`** when adding new components, layers, or dependencies.
- **Update `Readme.md`** when the public API (components, lib functions) changes.

---

## 12. Post-Quantum Cryptography Rules

- **Use `@noble/post-quantum` only**: Do not introduce any other PQC library (liboqs-js, crystals-kyber-js, etc.). The `@noble` suite is audited, pure TypeScript, and consistent with the rest of the noble crypto ecosystem in use.
- **Import with `.js` extension**: The package exports map requires explicit `.js` specifiers:
  ```typescript
  // ✅ Correct
  import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js"
  import { ml_kem768 } from "@noble/post-quantum/ml-kem.js"

  // ❌ Wrong
  import { ml_dsa65 } from "@noble/post-quantum/ml-dsa"  // module resolution error
  import { ml_dsa65 } from "@noble/post-quantum"          // root module throws
  ```
- **ml_dsa65.sign argument order is message-first**: `sign(messageBytes, secretKey)` NOT `sign(secretKey, messageBytes)`. This differs from the Web Crypto API convention.
  ```typescript
  // ✅ Correct
  const sig = ml_dsa65.sign(msgBytes, secretKey)
  // ❌ Wrong
  const sig = ml_dsa65.sign(secretKey, msgBytes)  // throws: wrong key length
  ```
- **ml_dsa65.verify argument order is `(sig, msg, pubKey)`**: `verify(signature, messageBytes, publicKey)`.
- **ML-KEM ciphertext key is `cipherText` (capital T)**: `ml_kem768.encapsulate()` returns `{ cipherText, sharedSecret }` — not `ciphertext`.
- **Never log or expose secret keys**: `secretKey` bytes MUST be masked in all UI displays. Use `formatBytesPreview()` or show only the first 8 bytes + `…[REDACTED]`.
- **All PQC operations are synchronous**: Unlike `sha256Hex`, the noble PQC functions are synchronous. Do not `await` them.
- **Keypairs are ephemeral**: For the demo, keypairs are generated on demand and not persisted. For production, secret keys MUST be stored in an HSM or secure enclave.
- **PQC tests must be determinism-agnostic**: ML-DSA and ML-KEM use internal randomness. Tests MUST NOT assert on exact key/signature/ciphertext values — only on structural properties (lengths) and logical properties (verify returns true/false, secrets match).
