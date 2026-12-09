"use client";

// The signed-in home (design Home; SPEC_DECISIONS 154): who is signed in where, as GET /v1/auth/me
// returned it, then, for each screen the role may see (roles.ts), what the bank already returns:
// facilities with loan counts by state, the newest tapes and the alert total. The console sums nothing.
import { canSee, navFor, ROLE_LABELS } from "@/config/roles";

import { HomeAlerts, HomeAuditor } from "./home-cards";
import { HomeFacilities } from "./home-facilities";
import { HomeTapes } from "./home-tapes";
import { useBankSession } from "./session-provider";

export function BankHome() {
  const { user, bank, role } = useBankSession();
  const screens = navFor(role);
  return (
    <div className="flex flex-col gap-10">
      <div data-testid="home-signed-in">
        <h1 className="text-[32px] leading-10 font-semibold tracking-[-0.02em]">
          {bank.bank_name}
        </h1>
        <p className="mt-1.5 text-xl leading-7 text-ink-2">
          Signed in to {bank.bank_name} as {user.display_name} ({ROLE_LABELS[role]}).
        </p>
      </div>
      <p className="sr-only" data-testid="home-screens">
        {screens.length > 0
          ? "Choose a screen in the navigation."
          : "The screens for your role are not in the console yet."}
      </p>
      {canSee(role, "facilities") ? <HomeFacilities /> : null}
      {canSee(role, "tapes") || canSee(role, "alerts") ? (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_330px]">
          {canSee(role, "tapes") ? <HomeTapes /> : <div />}
          {canSee(role, "alerts") ? <HomeAlerts /> : null}
        </div>
      ) : null}
      {canSee(role, "auditor") ? <HomeAuditor /> : null}
    </div>
  );
}
