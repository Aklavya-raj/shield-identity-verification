"use client"

import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import QrPresenter from "@/components/shield/qr-presenter"
import { readable, Section } from "@/components/shield/shared"
import type { HolderCheck } from "@/components/shield/use-holder-check"
import { createWallet, readFields } from "@/lib/shield/wallet"
import type { Wallet } from "@/lib/shield/wallet"
import type { SignedCredential } from "@/lib/shield/api/types"

interface WalletViewProps {
  wallet: Wallet | null
  onWalletChange: (wallet: Wallet) => void
  onPresent: (credential: SignedCredential) => void
  holderCheck: HolderCheck
}

/** Seconds left, or 0 once the request has expired. */
function useSecondsLeft(expiresAt: string | null): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!expiresAt) return
    const timer = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(timer)
  }, [expiresAt])
  return expiresAt ? Math.max(0, Math.ceil((Date.parse(expiresAt) - now) / 1000)) : 0
}

export default function WalletView({
  wallet,
  onWalletChange,
  onPresent,
  holderCheck,
}: WalletViewProps): React.JSX.Element {
  const [busy, setBusy] = useState(false)
  const credential = wallet?.credential ?? null
  const fields = credential && readFields(credential)
  const request = holderCheck.state.step === "pending" ? holderCheck.state.challenge : null
  const secondsLeft = useSecondsLeft(request?.expires_at ?? null)

  async function newKey(): Promise<void> {
    if (wallet && !window.confirm("Make a new key? The current key and credential will be lost.")) return
    setBusy(true)
    try {
      onWalletChange(await createWallet())
    } finally {
      setBusy(false)
    }
  }

  return (
    <Section title="Student wallet">
      <p className="text-sm mb-4">
        Holds the student&apos;s own ML-DSA-65 key, made in this page by the @noble/post-quantum library. The private half
        is never sent anywhere. The wallet is lost when you refresh the page.
      </p>
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <Button size="sm" variant={wallet ? "secondary" : "default"} disabled={busy} onClick={() => void newKey()}>
          {wallet ? "Make a new key" : "Create wallet key"}
        </Button>
        {wallet && (
          <span>
            Public key fingerprint{" "}
            <span className="font-mono text-xs text-slate-400">{wallet.fingerprint.slice(0, 16)}...</span>
          </span>
        )}
      </div>
      {request && (
        <div role="alert" className="mt-4 p-4 rounded-lg bg-amber-500/10 border border-amber-500/30 text-sm">
          <p className="font-semibold text-amber-200">
            {request.verifier_id} asks you to prove you hold this credential.
          </p>
          <p className="mt-1">
            Purpose: {readable(request.purpose).toLowerCase()}.{" "}
            {secondsLeft > 0 ? `${secondsLeft} seconds left.` : "This request has expired."} Approve only if you are at
            this desk now.
          </p>
          <div className="flex gap-3 mt-3">
            <Button
              size="sm"
              disabled={!credential || secondsLeft === 0}
              onClick={() => wallet && void holderCheck.approve(wallet)}
            >
              Approve and sign
            </Button>
            <Button size="sm" variant="secondary" onClick={() => void holderCheck.decline()}>
              Refuse
            </Button>
          </div>
          {!credential && <p className="mt-2 text-slate-400">This wallet has no credential, so it cannot sign.</p>}
        </div>
      )}
      {holderCheck.state.step === "decided" && holderCheck.state.proof && (
        <p className="mt-4 text-sm">Your reply was sent. The verifier sees the decision.</p>
      )}
      {wallet && !credential && (
        <p className="mt-4 text-sm">No credential yet. The issuer can now issue one to this wallet.</p>
      )}
      {credential && fields && (
        <div className="mt-4 p-4 rounded-lg bg-slate-800/40 border border-slate-700/50">
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
            <dt className="text-slate-400">Reference</dt>
            <dd className="font-mono text-cyan-300">{fields.reference}</dd>
            <dt className="text-slate-400">Version</dt>
            <dd>{fields.version}</dd>
            <dt className="text-slate-400">Expires</dt>
            <dd>{new Date(fields.expires_at).toLocaleString()}</dd>
            <dt className="text-slate-400">Credential</dt>
            <dd className="font-mono text-xs break-all">{fields.credential_id}</dd>
            <dt className="text-slate-400">Issuer</dt>
            <dd className="font-mono text-xs break-all">{fields.issuer_id}</dd>
          </dl>
          <div className="mt-4 flex flex-wrap items-start gap-3">
            <Button size="sm" onClick={() => onPresent(credential)}>
              Show to verifier
            </Button>
            <QrPresenter key={credential.signature} credential={credential} />
          </div>
          <p className="mt-2 text-xs text-slate-400">
            &ldquo;Show to verifier&rdquo; copies the credential to the verifier on this page, without a camera.
          </p>
        </div>
      )}
    </Section>
  )
}
