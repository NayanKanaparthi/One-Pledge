"use client";

// The ledger feature's data hooks (SPEC 8.1; SPEC_DECISIONS 84, 105): the operator's ledger and
// latest checkpoint from this console's server routes, and the operator's sign-in and sign-out. A 401
// means the session ended, so the page is rendered again and shows the sign-in form.
import { useRouter } from "next/navigation";
import { useState } from "react";

import type { ContractError } from "@/components/table/list-state";
import {
  operatorClient,
  type LedgerEventPage,
  type OperatorAnswer,
  type SignedCheckpoint,
} from "@/lib/api/operator-client";
import { useLoaded, type Loaded } from "@/lib/use-loaded";

export type LedgerEvent = LedgerEventPage["events"][number];
export type { LedgerEventPage, SignedCheckpoint };

function useOperatorRead<Data>(read: () => Promise<OperatorAnswer<Data>>, key: string) {
  const router = useRouter();
  return useLoaded<Data>(async () => {
    const answer = await read();
    if (answer.status === 401) router.refresh();
    return answer;
  }, key);
}

/** Every event up to the head seq, payloads included, as the registry returned them. */
export function useLedger(): Loaded<LedgerEventPage> {
  return useOperatorRead(operatorClient.ledger, "ledger");
}

export function useCheckpoint(): Loaded<SignedCheckpoint> {
  return useOperatorRead(operatorClient.checkpoint, "checkpoint");
}

export type SignInState =
  { status: "idle" | "submitting" } | { status: "error"; error?: ContractError };

export function useOperatorSignIn() {
  const router = useRouter();
  const [state, setState] = useState<SignInState>({ status: "idle" });

  async function signIn(password: string): Promise<boolean> {
    setState({ status: "submitting" });
    try {
      const answer = await operatorClient.signIn(password);
      if (answer.status === 204) {
        setState({ status: "idle" });
        router.refresh();
        return true;
      }
      setState({ status: "error", error: answer.error?.error });
    } catch {
      setState({ status: "error" });
    }
    return false;
  }

  async function signOut() {
    await operatorClient.signOut().catch(() => undefined);
    router.refresh();
  }

  return { state, signIn, signOut };
}
