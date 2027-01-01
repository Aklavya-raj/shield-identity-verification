/**
 * The whole workflow in a real browser: npm run build, then npm run test:browser
 *
 * Starts the built app, the real service on a throwaway register, and headless Chrome. Chrome's
 * camera is replaced by a video of the codes that the wallet really drew, so this tests the
 * reader but says nothing about real cameras, light or hands. Names are not resolved, so the
 * page cannot reach the internet.
 *
 *   --timings 20   time that many scans instead, and save them under research/benchmarks/raw/
 *   --shots DIR    also save pictures of the screens in DIR
 */
import { spawn } from "node:child_process"
import { mkdtempSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"

const option = (name) => (process.argv.includes(name) ? process.argv[process.argv.indexOf(name) + 1] : null)
const ROUNDS = Number(option("--timings") ?? 0)
const SHOTS = option("--shots")
const CHROME = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
const PASSWORD = "throwaway test password"
const DEBUG_PORT = 9411
const [WIDTH, HEIGHT] = [1280, 720]
const PICTURES_PER_CODE = 10.5 // Chrome plays 30 a second, so each code stays for 350 ms, as in the wallet

const folder = mkdtempSync(join(tmpdir(), "shield-browser-"))
const camera = join(folder, "camera.mjpeg")
const children = []
let failed = 0

const sleep = (ms) => new Promise((done) => setTimeout(done, ms))
const check = (ok, what, detail = "") => {
  console.log(ok ? "ok  " : "FAIL", what, ok ? "" : detail)
  if (!ok) failed += 1
}
function finish(code) {
  for (const child of children) {
    child.removeAllListeners("exit")
    child.kill()
  }
  rmSync(folder, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 })
  process.exit(code)
}
const answers = (url) => fetch(url).then((reply) => reply.ok, () => false)
async function ready(url, what) {
  for (let i = 0; i < 150; i++) {
    if (await answers(url)) return
    await sleep(200)
  }
  throw new Error(`${what} did not start`)
}
function start(command, args, log = "inherit") {
  const child = spawn(command, args, { stdio: ["ignore", "ignore", log], env: { ...process.env, PYTHONPATH: "." } })
  child.on("exit", (code) => {
    console.log("STOPPED", command, "ended early with", code)
    finish(1)
  })
  children.push(child)
}

/** The codes as JPEG pictures, one after the other. Chrome plays them in a loop. */
function film(jpegs) {
  const until = (index) => Math.round(index * PICTURES_PER_CODE)
  const pictures = jpegs.flatMap((jpeg, index) =>
    new Array(until(index + 1) - until(index)).fill(Buffer.from(jpeg, "base64")),
  )
  writeFileSync(camera, Buffer.concat(pictures))
}

async function main() {
  for (const port of [3000, 8000]) {
    if (await fetch(`http://127.0.0.1:${port}`).then(() => true, () => false)) {
      throw new Error(`Port ${port} is in use. Stop the app and the service first.`)
    }
  }
  start("backend/.venv/bin/python", ["test/browser/service.py", folder, PASSWORD])
  start(process.execPath, ["node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3000"])
  await Promise.all([ready("http://127.0.0.1:8000/health", "The service"), ready("http://127.0.0.1:3000", "The app")])
  // Chrome looks for the camera file when it starts, so service.py has written a grey picture. It
  // reads the file again each time the camera is opened.
  start(CHROME, [
    "--headless=new", `--remote-debugging-port=${DEBUG_PORT}`, `--user-data-dir=${join(folder, "chrome")}`,
    "--no-first-run", "--window-size=1300,1400", "--use-fake-device-for-media-stream",
    `--use-file-for-fake-video-capture=${camera}`,
    "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE localhost , EXCLUDE 127.0.0.1", "about:blank",
  ], "ignore")
  await ready(`http://127.0.0.1:${DEBUG_PORT}/json`, "Chrome")
  const page = (await (await fetch(`http://127.0.0.1:${DEBUG_PORT}/json`)).json()).find((tab) => tab.type === "page")

  const socket = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((done) => (socket.onopen = done))
  const waiting = new Map()
  const errors = []
  const outside = new Set()
  let calls = 0
  const send = (method, params = {}) =>
    new Promise((done) => {
      waiting.set(++calls, done)
      socket.send(JSON.stringify({ id: calls, method, params }))
    })
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data)
    if (message.id) return waiting.get(message.id)(message)
    const { method, params } = message
    if (method === "Page.javascriptDialogOpening") void send("Page.handleJavaScriptDialog", { accept: true })
    if (method === "Runtime.exceptionThrown") errors.push(params.exceptionDetails.exception?.description ?? params.exceptionDetails.text)
    if (method === "Runtime.consoleAPICalled" && params.type === "error") errors.push(params.args.map((a) => a.value ?? a.description).join(" "))
    if (method === "Network.requestWillBeSent") {
      const url = new URL(params.request.url)
      if (/^(http|ws)/.test(url.protocol) && !["127.0.0.1", "localhost"].includes(url.hostname)) outside.add(url.href)
    }
  }
  const js = async (expression) => {
    const { result } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true })
    if (result.exceptionDetails) throw new Error(`${expression.slice(0, 200)}: ${result.exceptionDetails.exception?.description}`)
    return result.result.value
  }
  const q = JSON.stringify
  const text = (selector = "main") => js(`document.querySelector(${q(selector)})?.innerText ?? ""`)
  const until = async (selector, wanted, limit = 8000) => {
    const end = Date.now() + limit
    let seen = ""
    while (Date.now() < end) {
      seen = await text(selector)
      if (seen.toLowerCase().includes(wanted.toLowerCase())) return check(true, wanted)
      await sleep(50)
    }
    check(false, wanted, `\n${seen.slice(-700)}`)
    throw new Error("The next steps depend on this one")
  }
  const click = (label) =>
    js(`(() => {
      const button = [...document.querySelectorAll("button, summary")].find((b) => b.offsetParent && b.innerText.trim() === ${q(label)})
      if (!button || button.disabled) throw new Error("No such button to press")
      button.click()
    })()`)
  const type = async (selector, value) => {
    await js(`(() => {
      const field = document.querySelector(${q(selector)})
      Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value").set.call(field, ${q(value)})
      field.dispatchEvent(new Event("input", { bubbles: true }))
    })()`)
    await sleep(60)
  }
  const shot = async (name) => {
    if (!SHOTS) return
    const { result } = await send("Page.captureScreenshot", { captureBeyondViewport: true })
    writeFileSync(join(SHOTS, `${name}.png`), Buffer.from(result.data, "base64"))
  }

  const SCAN = '[role="status"][aria-label="Scan"]'
  const HOLDER = '[aria-label="Holder check"]'
  const presented = () => js('document.querySelector("#presented-credential").value')
  const clear = () => type("#presented-credential", "")

  /** Draw the wallet's credential as codes and keep each picture, as a camera or a copier would. */
  const photograph = async () => {
    await click("Show as QR codes")
    await sleep(100)
    await click("Pause")
    const codes = []
    const total = Number((await text('[aria-label="QR codes"]')).match(/of (\d+)/)[1])
    while (codes.filter(Boolean).length < total) {
      await sleep(80)
      const code = await js(`(() => {
        const drawn = document.querySelector("canvas[data-frame]")
        const view = Object.assign(document.createElement("canvas"), { width: ${WIDTH}, height: ${HEIGHT} })
        const context = view.getContext("2d")
        context.fillStyle = "#888"
        context.fillRect(0, 0, ${WIDTH}, ${HEIGHT})
        context.drawImage(drawn, ${(WIDTH - HEIGHT) / 2}, 0, ${HEIGHT}, ${HEIGHT})
        return {
          number: Number(drawn.dataset.frame),
          jpeg: view.toDataURL("image/jpeg", 0.9).split(",")[1],
          png: drawn.toDataURL("image/png").split(",")[1],
        }
      })()`)
      codes[code.number - 1] = code
      await click("Next")
    }
    await click("Hide codes")
    return codes
  }
  let batch = 0
  const choosePictures = async (codes) => {
    batch += 1
    const files = codes.map((code, index) => {
      const file = join(folder, `${batch}-${index}.png`)
      writeFileSync(file, Buffer.from(code.png, "base64"))
      return file
    })
    const { result } = await send("DOM.getDocument")
    const input = await send("DOM.querySelector", {
      nodeId: result.root.nodeId,
      selector: '[aria-label="QR codes: video or picture files"]',
    })
    await send("DOM.setFileInputFiles", { files, nodeId: input.result.nodeId })
  }
  const allowCamera = (setting) =>
    send("Browser.setPermission", { permission: { name: "camera" }, setting, origin: "http://localhost:3000" })
  const scanWithCamera = async (codes) => {
    film(codes.map((code) => code.jpeg))
    await click("Scan with the camera")
  }
  const enrol = async (reference, name) => {
    await click("Wallet")
    await click(await js('[...document.querySelectorAll("button")].some((b) => b.offsetParent && b.innerText === "Make a new key")') ? "Make a new key" : "Create wallet key")
    await sleep(500)
    await click("Issuer")
    await type("#student-reference", reference)
    await type("#student-name", name)
    await click("Register student")
    await until("main", `Registered ${reference}`)
    await type("#lookup-reference", reference)
    await click("Look up")
    await until("main", `Found ${reference}`)
    await click("Issue credential")
    await until("main", "now in the wallet")
    await click("Wallet")
  }
  const ask = async () => {
    await click("Ask holder for proof")
    await until(HOLDER, "Pending: waiting for the wallet to reply")
  }

  for (const domain of ["Page", "Runtime", "Network", "DOM"]) await send(`${domain}.enable`)
  await allowCamera("granted")
  await send("Page.navigate", { url: "http://localhost:3000" })
  await until("main", "records_desk-") // only the service knows this, so the page is running

  await click("Issuer")
  await until("main", "Service ready")
  await type("#issuer-password", PASSWORD)
  await click("Sign in")
  await until("main", "Signed in until")
  await enrol("DEMO-QR1", "Asha Invented")
  const codes = await photograph()
  console.log(`    ${codes.length} codes for one credential`)

  if (ROUNDS) {
    await click("Verifier")
    film(codes.map((code) => code.jpeg))
    for (let round = 1; round <= ROUNDS; round++) {
      await clear()
      await sleep(Math.random() * 350) // start at any point of a code
      await click("Scan with the camera")
      await until(SCAN, "Scan complete", 40_000)
      await until("main", `${round} ${round === 1 ? "scan" : "scans"} timed`)
    }
    const csv = await js('fetch(document.querySelector(\'a[download="qr-scan-times.csv"]\').href).then((r) => r.text())')
    writeFileSync("research/benchmarks/raw/qr_scans.csv", csv)
    return
  }

  console.log("-- a complete scan, then the holder's proof")
  await click("Verifier")
  await scanWithCamera(codes)
  await until(SCAN, "Scan complete", 15_000)
  await shot("scan-complete")
  check((await text(SCAN)).includes("Nothing is verified yet"), "a complete scan says that nothing is verified")
  check((await text(HOLDER)).trim() === "" || !/GRANT|proven/.test(await text(HOLDER)), "a complete scan decides nothing")
  check(JSON.parse(await presented()).signature.length === 4412, "the whole signed credential arrived")
  await ask()
  await click("Wallet")
  await click("Approve and sign")
  await until("main", "Your reply was sent")
  await click("Verifier")
  await until(HOLDER, "Decision: GRANT. Holder proven.")
  await shot("granted")

  console.log("-- an incomplete scan, while a request runs out")
  await ask()
  const startedAt = Date.now()
  await scanWithCamera(codes.slice(0, -1))
  await until(SCAN, `Missing: ${codes.length}.`, 15_000)
  await shot("scan-incomplete")
  await until(SCAN, "Scan incomplete, so nothing was passed on. No new code was read for 30 seconds.", 45_000)
  await sleep(Math.max(0, 36_000 - (Date.now() - startedAt)))
  await click("Wallet")
  await until("main", "This request has expired")
  check(await js('[...document.querySelectorAll("button")].find((b) => b.innerText === "Approve and sign").disabled'), "an expired request cannot be signed")
  await click("Verifier")
  await click("Decide without a reply")
  await until(HOLDER, "Decision: REVIEW. Holder not proven.")
  await clear()
  await scanWithCamera(codes.slice(0, 3))
  await until(SCAN, "3 of", 15_000)
  await click("Stop scanning")
  await until(SCAN, "Scan incomplete, so nothing was passed on. Stopped.")
  check((await presented()) === "", "an incomplete scan passes nothing on")

  console.log("-- pictures: any order, repeats, missing, mixed, not ours")
  const shuffled = [...codes.slice(4), codes[6], ...codes.slice(0, 4).reverse()]
  await choosePictures(shuffled)
  await until(SCAN, "Scan complete", 20_000)
  await clear()
  await choosePictures(codes.filter((code) => code.number !== 2))
  await until(SCAN, "Missing: 2.", 20_000)
  check((await text(SCAN)).includes("Scan incomplete"), "a missing code is named")
  await click("Wallet")
  const second = await photograph()
  await click("Verifier")
  await choosePictures([...codes.slice(0, 5), ...second.slice(5)])
  await until(SCAN, "Scan incomplete, so nothing was passed on. 5 of", 20_000)
  check((await presented()) === "", "two transfers are not joined")

  console.log("-- someone else's wallet with a copy of the codes")
  await enrol("DEMO-QR2", "Copying Invented")
  await click("Verifier")
  await scanWithCamera(codes)
  await until(SCAN, "Scan complete", 15_000)
  await click("Check credential")
  await until("main", "Issuer's signature is valid")
  check(!(await text(HOLDER)).includes("GRANT"), "the copied credential is real, but that grants nothing")
  await ask()
  await click("Decide without a reply")
  await until(HOLDER, "Decision: REVIEW. Holder not proven.")
  await ask()
  await click("Wallet")
  await click("Approve and sign")
  await until("main", "Your reply was sent")
  await click("Verifier")
  await until(HOLDER, "Decision: DENY. Holder not proven.")
  await shot("copied")

  console.log("-- no camera")
  await clear()
  await allowCamera("denied")
  await click("Scan with the camera")
  await until(SCAN, "The camera is not available or not allowed")
  await choosePictures(codes)
  await until(SCAN, "Scan complete", 20_000)

  console.log("-- every screen, wide and narrow")
  const screens = {
    Overview: "Policy rules proved", Issuer: "Register student", Wallet: "Student wallet", Verifier: "Verifier view",
    Policy: "records_desk-", "Audit log": "Audit log", Research: "Simple rule", "Identity Register": "Student wallet",
  }
  for (const width of [1300, 375]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false })
    for (const [name, wanted] of Object.entries(screens)) {
      await click(name)
      await until("main", wanted)
      await sleep(150)
      const spill = await js("document.documentElement.scrollWidth - innerWidth")
      check(spill <= 0, `${name} fits ${width} pixels`, `${spill} too wide`)
      await shot(`${name.toLowerCase().replaceAll(" ", "-")}-${width}`)
    }
  }
  await send("Emulation.clearDeviceMetricsOverride")
  await click("Earlier project: GSP Security Platform")
  for (const name of ["Session Summary", "Input Validator", "Biometric Capture", "Encryption Pipeline", "ID Design", "QR Generator", "Audit Trail", "PQC Layer"]) {
    await click(name)
    await sleep(200)
    check(await js(`document.querySelector('[aria-current="page"]').innerText === ${q(name)}`), `${name} opens`)
  }
  check(errors.length === 0, "no page errors", errors.join("\n"))
  check(outside.size === 0, "no requests to other computers", [...outside].join(" "))
}

process.on("SIGINT", () => finish(130))
main().then(
  () => {
    console.log(failed ? `${failed} checks failed` : "All checks passed")
    finish(failed ? 1 : 0)
  },
  (error) => {
    console.log("STOPPED", error.message)
    finish(1)
  },
)
