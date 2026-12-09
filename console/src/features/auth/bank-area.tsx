"use client";

// The frame of every page that needs a bank login (SPEC_DECISIONS 75): checking, error, or the
// shell with the role's navigation from roles.ts, the login's context line and Sign out.
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { navFor, ROLE_LABELS } from "@/config/roles";

import { BUTTON } from "@/components/ui/controls";

import { SessionProvider, useSessionState } from "./session-provider";
import { cn } from "@/lib/utils";

export function BankArea({ children }: { children: ReactNode }) {
  const state = useSessionState();
  const pathname = usePathname();

  if (state.status !== "ready") {
    return (
      <AppShell nav={[]}>
        {state.status === "loading" ? (
          <LoadingState what="your sign-in" />
        ) : (
          <ErrorState error={state.error} />
        )}
      </AppShell>
    );
  }

  const { session } = state;
  return (
    <SessionProvider session={session}>
      <AppShell
        nav={navFor(session.role)}
        currentHref={pathname}
        context={`${session.bank.bank_name} · ${ROLE_LABELS[session.role]} · ${session.user.email}`}
        headerAction={
          <button
            type="button"
            onClick={session.signOut}
            data-testid="sign-out"
            className={cn(BUTTON, "h-9 px-3")}
          >
            Sign out
          </button>
        }
      >
        {children}
      </AppShell>
    </SessionProvider>
  );
}
