"use client";

// Bank, email and password; reports the result of useLogin (SPEC 6.2; SPEC_DECISIONS 74). An error
// shows the contract code and message and never the email or password.
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { BANKS, type BankCode } from "@/config/banks";

import { useLogin } from "./use-login";
import { PRIMARY_BUTTON } from "@/components/ui/controls";

const FIELD =
  "mt-1 block w-full rounded-lg border border-input bg-surface px-3 py-2 text-ink text-sm focus-visible:outline-2 focus-visible:outline-ring";

export function LoginForm() {
  const router = useRouter();
  const { state, login } = useLogin();
  const [bankCode, setBankCode] = useState<BankCode>("HARBOR");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const bank = BANKS.find((candidate) => candidate.code === bankCode);
    if (!bank) return;
    if (await login(bank, email, password)) {
      router.push("/");
    } else {
      setPassword("");
    }
  }

  return (
    <form onSubmit={onSubmit} className="op-card mt-6 max-w-sm space-y-4" data-testid="login-form">
      <fieldset>
        <legend className="text-sm font-medium">Bank</legend>
        <div className="mt-1 flex gap-4">
          {BANKS.map((bank) => (
            <label key={bank.code} className="flex items-center gap-2 text-sm">
              <input
                type="radio"
                name="bank"
                value={bank.code}
                checked={bankCode === bank.code}
                onChange={() => setBankCode(bank.code)}
                data-testid={`login-bank-${bank.code}`}
              />
              {bank.label}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="block text-sm font-medium">
        Email
        <input
          type="email"
          required
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          className={FIELD}
          data-testid="login-email"
        />
      </label>
      <label className="block text-sm font-medium">
        Password
        <input
          type="password"
          required
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          className={FIELD}
          data-testid="login-password"
        />
      </label>
      {state.status === "error" ? (
        <div
          role="alert"
          className="op-tone-problem rounded-xl border border-[var(--tone-line)] bg-[var(--tone-bg)] px-4 py-3 text-sm"
        >
          {state.code ? (
            <p className="font-mono font-medium" data-testid="login-error-code">
              {state.code}
            </p>
          ) : null}
          <p data-testid="login-error-message">{state.message}</p>
          {state.code === "LOGIN_RATE_LIMITED" ? (
            <p data-testid="login-retry-after">
              Too many failed sign-ins.
              {state.retryAfterSeconds
                ? ` Try again in ${state.retryAfterSeconds} seconds.`
                : " Try again later."}
            </p>
          ) : null}
        </div>
      ) : null}
      <button type="submit" disabled={state.status === "submitting"} className={PRIMARY_BUTTON}>
        {state.status === "submitting" ? "Signing in" : "Sign in"}
      </button>
    </form>
  );
}
