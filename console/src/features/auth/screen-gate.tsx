"use client";

// A screen's page shows its content only to a role that roles.ts gives the screen
// (SPEC_DECISIONS 10, 75). Any other role sees a message and no data, and nothing is requested.
import type { ReactNode } from "react";

import { canSee, type ScreenId } from "@/config/roles";

import { useBankSession } from "./session-provider";

export function ScreenGate({ screen, children }: { screen: ScreenId; children: ReactNode }) {
  const { role } = useBankSession();
  if (!canSee(role, screen)) {
    return (
      <p role="alert" className="py-6 text-sm" data-testid="screen-not-available">
        This screen is not available for your role.
      </p>
    );
  }
  return <>{children}</>;
}
