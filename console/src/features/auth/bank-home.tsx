"use client";

// The signed-in home: who is signed in where, as GET /v1/auth/me returned it.
import { navFor, ROLE_LABELS } from "@/config/roles";

import { useBankSession } from "./session-provider";

export function BankHome() {
  const { user, bank, role } = useBankSession();
  const screens = navFor(role);
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">OnePledge console</h1>
      <p className="mt-2 max-w-prose" data-testid="home-signed-in">
        Signed in to {bank.bank_name} as {user.display_name} ({ROLE_LABELS[role]}).
      </p>
      <p className="mt-2 max-w-prose text-muted-foreground" data-testid="home-screens">
        {screens.length > 0
          ? "Choose a screen in the navigation."
          : "The screens for your role are not in the console yet."}
      </p>
    </>
  );
}
