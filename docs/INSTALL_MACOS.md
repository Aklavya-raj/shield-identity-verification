# Install SHIELD on a MacBook with an M1 chip

**Tested on 1 January 2027** from a fresh copy of the repository: MacBook Air M1, 8 GB, macOS 27.4, Node.js 26.1.0, npm 11.13.0, Python 3.14.7. Node.js 22.24.0 was tested as well. **Other computers were not tested.**

You need the internet for steps 1 to 3 and 5. After that, SHIELD works offline. Allow about 2.5 GB of disk space.

## 1. Install the tools

With [Homebrew](https://brew.sh):

```bash
brew install git node python@3.14
node --version       # 22 or later
python3.14 --version
```

## 2. Get the code

```bash
git clone https://github.com/Aklavya-raj/shield-identity-verification.git
cd shield-identity-verification
```

## 3. Install the packages

```bash
npm ci
python3.14 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
```

`npm ci` installs the exact versions in the lockfile.

## 4. Prepare the register

```bash
backend/.venv/bin/python -m backend.manage migrate
backend/.venv/bin/python -m backend.manage set-issuer-password
backend/.venv/bin/python -m backend.manage seed
```

- `set-issuer-password` also creates the issuer's signing key. **If you forget the password, the key cannot be recovered.**
- `seed` adds four made-up students. It asks for the same password.

## 5. Optional parts

| For | Command |
|---|---|
| The face check | `backend/.venv/bin/python -m backend.manage fetch-face-models` |
| Rendered faces to try it with (about 100 MB) | `backend/.venv/bin/python research/face_comparison/fetch_data.py` |
| The experiments and all tests | `backend/.venv/bin/python -m pip install -r research/requirements.txt` |

The rendered faces are for non-commercial research only.

## 6. Start it

Use two Terminal windows, both in the project folder.

```bash
npm run backend      # window 1
```

```bash
npm run build && npm run start      # window 2
```

Open <http://localhost:3000>. The **Overview** screen should say **Ready** and **11 of 11**. Press Control-C in each window to stop.

For development, use `npm run dev` in window 2 instead.

## 7. Check the installation

```bash
npm run test:backend         # needs research/requirements.txt as well
npx vitest run
backend/.venv/bin/python -m backend.manage check-policy
npm run test:browser         # needs Google Chrome and a build; stop both windows first
```

Without the optional face files, two tests are skipped.

## If something goes wrong

| What you see | What to do |
|---|---|
| `Service not available` on the page | Start window 1. Open the page at `localhost:3000`, not another address |
| "The register needs the migrate command" | Run `migrate` from step 4, then restart the service |
| "No issuer password is set" | Run `set-issuer-password` |
| "The issuer's signing key is missing" | Put `backend/.data/issuer/signing-key.json` back from a copy. If it is gone for good, add `--replace-issuer-key` and issue every credential again |
| Port 3000 or 8000 is in use | Stop the other program. `lsof -nP -iTCP:8000 -sTCP:LISTEN` shows which one it is |
| The camera does not open | Allow it in System Settings, Privacy & Security, Camera. Or use pictures, or paste the credential |
| "Too many sign-in attempts" | Wait one minute |
| `npm run test:browser` cannot find Chrome | Install Google Chrome in the Applications folder |

## Update or remove

- **Update:** `git pull`, repeat step 3, then run `migrate`. Your register is kept.
- **Start again with an empty register:** stop the service and move `backend/.data/` somewhere else. It holds the register and the issuer's key, so **keep it if you still need those credentials**.
- **Remove:** delete the project folder. Nothing is installed outside it except the tools in step 1.
