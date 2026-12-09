"use client";

// The operator's sign-in form and sign-out button (SPEC 6.2, 8.1; SPEC_DECISIONS 20, 104). The
// password goes to this console's server only; an error shows the code and message, clears the
// field and never repeats what was typed.
import { useState, type FormEvent } from "react";

import { ErrorState } from "@/components/state/error-state";
import { BUTTON, FIELD, LABEL, PRIMARY_BUTTON } from "@/components/ui/controls";

import { useOperatorSignIn } from "./use-ledger";
import { cn } from "@/lib/utils";

export function OperatorLogin() {
  const { state, signIn } = useOperatorSignIn();
  const [password, setPassword] = useState("");

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password === "") return;
    if (!(await signIn(password))) setPassword("");
  }

  return (
    <>
      <h1 className="text-[32px] leading-10 font-semibold tracking-[-0.02em]">Operator sign in</h1>
      <p className="mt-2 max-w-prose text-xl leading-7 text-ink-2">
        The OnePledge operator signs in to this console only. It is not a bank login.
      </p>
      <form
        onSubmit={onSubmit}
        className="op-card mt-6 max-w-sm space-y-4"
        data-testid="operator-login"
      >
        <label className={LABEL}>
          Operator password
          <input
            type="password"
            required
            autoComplete="current-password"
            className={cn(FIELD, "mt-1.5")}
            data-testid="operator-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <button
          type="submit"
          className={PRIMARY_BUTTON}
          data-testid="operator-sign-in"
          disabled={state.status === "submitting"}
        >
          {state.status === "submitting" ? "Signing in" : "Sign in"}
        </button>
        {state.status === "error" ? <ErrorState error={state.error} /> : null}
      </form>
    </>
  );
}

export function OperatorSignOut() {
  const { signOut } = useOperatorSignIn();
  return (
    <button
      type="button"
      className={cn(BUTTON, "h-9 px-3")}
      data-testid="operator-sign-out"
      onClick={signOut}
    >
      Sign out
    </button>
  );
}
