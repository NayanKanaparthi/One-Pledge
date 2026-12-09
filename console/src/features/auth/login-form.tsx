"use client";

// Bank, email and password; reports the result of useLogin (SPEC 6.2; SPEC_DECISIONS 74). An error
// shows the contract code and message and never the email or password.
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { BANKS, type BankCode } from "@/config/banks";

import { FIELD, LABEL, PRIMARY_BUTTON } from "@/components/ui/controls";
import { cn } from "@/lib/utils";

import { useLogin } from "./use-login";

const BANK_CARD =
  "flex h-10 flex-1 cursor-pointer items-center gap-2 rounded-lg border border-line-strong bg-surface px-3 text-sm font-semibold transition-[border-color,box-shadow,background-color] duration-150 hover:bg-row-hover focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent";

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
    <form
      onSubmit={onSubmit}
      className="flex flex-col gap-5 rounded-xl border border-line bg-surface p-6"
      data-testid="login-form"
    >
      <fieldset className="min-w-0">
        <legend className={cn(LABEL, "mb-2")}>Bank</legend>
        <div className="flex gap-2">
          {BANKS.map((bank) => (
            <label
              key={bank.code}
              className={cn(
                BANK_CARD,
                bankCode === bank.code && "border-ink shadow-[inset_0_0_0_1px_var(--ink)]",
              )}
            >
              <input
                type="radio"
                name="bank"
                value={bank.code}
                checked={bankCode === bank.code}
                onChange={() => setBankCode(bank.code)}
                data-testid={`login-bank-${bank.code}`}
                className="size-4 accent-accent"
              />
              {bank.label}
            </label>
          ))}
        </div>
      </fieldset>
      <label className={cn(LABEL, "flex flex-col gap-2")}>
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
      <label className={cn(LABEL, "flex flex-col gap-2")}>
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
          className="flex flex-col gap-1 rounded-lg border border-[#f4cbc6] bg-bad-bg px-3.5 py-3 text-sm"
        >
          {state.code ? (
            <p
              className="font-mono text-[13px] font-semibold text-bad"
              data-testid="login-error-code"
            >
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
