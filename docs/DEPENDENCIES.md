# Dependencies and licences

**Checked on 1 January 2027** from `package-lock.json` and the installed Python packages. This is an inventory, not legal advice.

**SHIELD itself has no licence file yet.** Without one, others may read the public code but have no clear permission to reuse it. The team must choose.

## Models and data

| Item | Used for | Licence | In this repository |
|---|---|---|---|
| YuNet, OpenCV Zoo | Finds a face | MIT | No, downloaded |
| SFace, OpenCV Zoo | Turns a face into numbers | Apache 2.0. Its training photos are not described | No, downloaded |
| DigiFace-1M, Microsoft | Rendered faces for testing | Research Use of Data Agreement 1.0: **non-commercial research only** | No pictures. Error totals only |
| Login Data Set for Risk-Based Authentication, 1.0.0 | Patterns of return visits | CC BY 4.0, [doi:10.5281/zenodo.6782156](https://doi.org/10.5281/zenodo.6782156) | Sessions and counts made from it, with credit |
| NIST and Wycheproof test vectors | Checking the cryptography | NIST: US government work. Wycheproof: Apache 2.0 | A selection |

## Python: the local service

| Package | Version | Licence | Used for |
|---|---|---|---|
| fastapi | 0.169.1 | MIT | The service |
| uvicorn | 0.58.0 | BSD-3-Clause | Runs it |
| pydantic | 2.14.4 | MIT | Checks requests |
| SQLAlchemy | 2.1.10 | MIT | The register |
| alembic | 1.20.1 | MIT | Database migrations |
| cryptography | 51.0.1 | Apache-2.0 or BSD-3-Clause | ML-DSA-65, ML-KEM-768, AES-256-GCM, HKDF |
| lark | 1.3.1 | MIT | Reads the policy |
| z3-solver | 5.5.0.0 | MIT | Proves the policy |
| onnxruntime | 1.32.0 | MIT | Runs the face models |
| opencv-python-headless | 5.1.0.95 | Apache-2.0 | Reads and aligns pictures |
| numpy | 2.6.0 | BSD-3-Clause and others | Numbers |
| httpx, pytest | 0.29.0, 9.2.0 | BSD-3-Clause, MIT | Tests |

The other 23 packages they need use MIT, MIT-0, BSD, Apache-2.0 and PSF-2.0 licences, except `certifi`, which uses MPL-2.0. All exact versions are in `backend/requirements.txt`.

## Python: experiments only

| Package | Version | Licence |
|---|---|---|
| scikit-learn | 1.10.0 | BSD-3-Clause |
| xgboost | 3.5.0 | Apache-2.0 |
| torch | 2.16.0 | BSD-3-Clause with parts under other permissive licences |
| matplotlib | 3.11.2 | Matplotlib licence, based on PSF |

The other 20 use BSD, MIT, MIT-CMU and Apache-2.0 licences. Versions are in `research/requirements.txt`.

## JavaScript

| Package | Version | Licence | Used for |
|---|---|---|---|
| next, react, react-dom | 16.5.3, 19.2.0 | MIT | The page |
| @noble/post-quantum | 0.7.1 | MIT | ML-DSA-65 in the wallet, ML-KEM-768 |
| @noble/hashes | 2.4.0 | MIT | HMAC-SHA3 |
| qrcode.react | 4.2.0 | ISC | Draws QR codes |
| jsqr | 1.4.0 | Apache-2.0 | Reads QR codes |
| zod | 3.25.76 | MIT | Checks the service's replies |
| tailwindcss, Radix UI, lucide-react | 4.1.18, several, 0.454.0 | MIT, MIT, ISC | Look and controls |
| framer-motion, js-sha3, jspdf, reactflow | 12.23.26, 0.8.0, 2.5.2, 11.11.4 | MIT | Earlier project's screens |
| typescript, vitest, eslint | 5.9.3, 1.6.1, 9.39.5 | Apache-2.0, MIT, MIT | Development |

The lockfile lists 750 packages, counting versions for other systems:

| Licence | Packages |
|---|---|
| MIT | 624 |
| ISC | 39 |
| Apache-2.0 | 37 |
| MPL-2.0 (`lightningcss`, `axe-core`) | 13 |
| BSD-2-Clause and BSD-3-Clause | 11 |
| LGPL-3.0-or-later, alone or with others (`sharp`, an optional part of Next.js for images) | 14 |
| Others, all permissive or a choice | 12 |

MPL and LGPL ask for changes to those packages to be shared. We changed none. Anyone who distributes a built copy should check this again.

Several packages in `package.json` came with the original page template and are used only by unused interface parts.

## Known security problems

From `npm audit` and `pip-audit` on 1 January 2027. **None is fixed yet.** Each fix is a new major version, which needs its own testing, or is not available.

| Package | Severity | Reached here? | Fix |
|---|---|---|---|
| jspdf 2.5.2, with dompurify | Critical, high | **Only in the earlier project's PDF report**, which writes plain text. The HTML function that uses dompurify is never called | jspdf 4.2.1 |
| zod 3.25.76 | High: very large lists can use up memory | Only for replies from our own local service | zod 4.6.7 |
| vitest 1.6.1, with vite, vite-node, esbuild, tinypool | Critical and moderate | **Development only**, not in the built page. Do not run Vitest's browser interface or open untrusted sites while tests run | vitest 5 |
| pillow 13.0.0 | CVE-2026-137940: a crafted picture can crash one calculation | Only installed with Matplotlib. SHIELD reads photos with OpenCV | None listed |

Repeat the check (this sends package names and versions to the npm and PyPI services):

```bash
npm audit
```
