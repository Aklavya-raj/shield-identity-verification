import { useCallback, useState } from "react"
import { describe } from "@/components/shield/shared"
import { createShieldClient, ShieldApiError } from "@/lib/shield/api/client"
import { proveHolder } from "@/lib/shield/holder-proof"
import type { Challenge, Decision, HolderProof, SignedCredential, StaffCard } from "@/lib/shield/api/types"
import type { Wallet } from "@/lib/shield/wallet"

const client = createShieldClient()
const VERIFIER_ID = "records-desk-1"

export type HolderCheckState =
  | { step: "idle" }
  | { step: "working" }
  | { step: "pending"; challenge: Challenge; credential: SignedCredential }
  | { step: "decided"; decision: Decision; proof: HolderProof | null; credential: SignedCredential }
  | { step: "refused"; message: string }
  | { step: "unavailable"; message: string }

export interface HolderCheck {
  state: HolderCheckState
  /** Optional photo of the person at the desk. Dropped once a decision is made. */
  photo: string | null
  setPhoto: (photo: string | null) => void
  /** Optional: what staff saw on the person's university card. Dropped with the photo. */
  staffCard: StaffCard | null
  setStaffCard: (staffCard: StaffCard | null) => void
  /** Verifier: start a session for this credential and ask the holder to prove their key. */
  ask: (credential: SignedCredential) => Promise<void>
  /** Wallet: sign the request. */
  approve: (wallet: Wallet) => Promise<void>
  /** Wallet refused, or nobody replied: decide without a proof. */
  decline: () => Promise<void>
  /** Demonstration: send the reply that was just used a second time. */
  repeat: () => Promise<void>
  reset: () => void
}

/** One check of one holder, from the verifier's request to the service's decision. */
export function useHolderCheck(): HolderCheck {
  const [state, setState] = useState<HolderCheckState>({ step: "idle" })

  const [photo, setPhoto] = useState<string | null>(null)
  const [staffCard, setStaffCard] = useState<StaffCard | null>(null)

  const run = useCallback(async (action: () => Promise<HolderCheckState>): Promise<void> => {
    setState({ step: "working" })
    try {
      setState(await action())
    } catch (error) {
      // No answer, or one that makes no sense, is never shown as a result.
      const refused = error instanceof ShieldApiError && error.status >= 400 && error.status < 500
      setState({ step: refused ? "refused" : "unavailable", message: describe(error) })
    }
  }, [])

  const submit = async (
    sessionId: string,
    credential: SignedCredential,
    proof: HolderProof | null,
  ): Promise<HolderCheckState> => {
    const decision = await client.decide(sessionId, credential, proof, photo, staffCard)
    setPhoto(null)
    setStaffCard(null)
    return { step: "decided", decision, proof, credential }
  }

  return {
    state,
    photo,
    setPhoto,
    staffCard,
    setStaffCard,
    ask: (credential) =>
      run(async () => {
        const session = await client.startVerification(VERIFIER_ID)
        return { step: "pending", challenge: await client.issueChallenge(session.id), credential }
      }),
    approve: async (wallet) => {
      if (state.step !== "pending") return
      const { challenge, credential } = state
      await run(async () => submit(challenge.session_id, credential, await proveHolder(wallet, challenge)))
    },
    decline: async () => {
      if (state.step !== "pending") return
      const { challenge, credential } = state
      await run(() => submit(challenge.session_id, credential, null))
    },
    repeat: async () => {
      if (state.step !== "decided" || !state.proof) return
      const { decision, credential, proof } = state
      await run(() => submit(decision.session_id, credential, proof))
    },
    reset: useCallback(() => {
      setState({ step: "idle" })
      setPhoto(null)
      setStaffCard(null)
    }, []),
  }
}
