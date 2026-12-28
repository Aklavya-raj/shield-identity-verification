"use client"

import { useState } from "react"
import { Button } from "@/components/ui/button"
import { Section } from "@/components/shield/shared"
import { createWallet, readFields } from "@/lib/shield/wallet"
import type { Wallet } from "@/lib/shield/wallet"
import type { SignedCredential } from "@/lib/shield/api/types"

interface WalletViewProps {
  wallet: Wallet | null
  onWalletChange: (wallet: Wallet) => void
  onPresent: (credential: SignedCredential) => void
}

export default function WalletView({ wallet, onWalletChange, onPresent }: WalletViewProps): React.JSX.Element {
  const [busy, setBusy] = useState(false)
  const credential = wallet?.credential ?? null
  const fields = credential && readFields(credential)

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
          <Button size="sm" className="mt-4" onClick={() => onPresent(credential)}>
            Show to verifier
          </Button>
        </div>
      )}
    </Section>
  )
}
