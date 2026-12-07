"use client";

// The operator's sign-in form and sign-out button (SPEC 6.2, 8.1; SPEC_DECISIONS 20, 104). The
// password goes to this console's server only; an error shows the code and message, clears the
// field and never repeats what was typed.
import { useState, type FormEvent } from "react";

import { ErrorState } from "@/components/state/error-state";

import { useOperatorSignIn } from "./use-ledger";

const FIELD =
  "mt-1 block w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-ring";
const BUTTON =
  "rounded-md border border-border px-3 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-ring disabled:opacity-50";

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
      <h1 className="text-2xl font-semibold tracking-tight">Operator sign in</h1>
      <p className="mt-2 max-w-prose text-muted-foreground">
        The OnePledge operator signs in to this console only. It is not a bank login.
      </p>
      <form onSubmit={onSubmit} className="mt-6 max-w-sm space-y-4" data-testid="operator-login">
        <label className="block text-sm font-medium">
          Operator password
          <input
            type="password"
            required
            autoComplete="current-password"
            className={FIELD}
            data-testid="operator-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <button
          type="submit"
          className={BUTTON}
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
    <button type="button" className={BUTTON} data-testid="operator-sign-out" onClick={signOut}>
      Sign out
    </button>
  );
}
