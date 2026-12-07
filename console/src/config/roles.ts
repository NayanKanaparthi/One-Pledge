// The one place that says which bank role sees which screen and may use which action (SPEC 6.2;
// SPEC_DECISIONS 9, 10, 76). Navigation, page guards and action buttons read this file; no other
// file checks a role, so who the auditor is changes here only. The bank still enforces every role.
import type { components } from "@/generated/bank_agent";

export type Role = components["schemas"]["Role"];

export type ScreenId = "facilities" | "tapes" | "loans" | "alerts" | "certificates" | "auditor";

export interface Screen {
  label: string;
  href: string;
  /** True once the screen's page exists; navigation links only built screens. */
  built: boolean;
}

export const SCREENS: Readonly<Record<ScreenId, Screen>> = {
  facilities: { label: "Facilities", href: "/facilities", built: true },
  tapes: { label: "Tapes", href: "/tapes", built: true },
  loans: { label: "Loans", href: "/loans", built: false },
  alerts: { label: "Alerts", href: "/alerts", built: false },
  certificates: { label: "Certificates", href: "/certificates", built: true },
  auditor: { label: "Auditor", href: "/auditor", built: false },
};

export type Action =
  | "UPLOAD_BACK_BOOK"
  | "UPLOAD_PLEDGE"
  | "UPLOAD_RELEASE"
  | "START_REVIEW"
  | "SUBMIT_POSITION"
  | "RELEASE_LOANS"
  | "REGISTRY_SYNC"
  | "RETRY_TAPE"
  | "VERIFY_INTEGRITY";

const BANK_SCREENS: readonly ScreenId[] = [
  "facilities",
  "tapes",
  "loans",
  "alerts",
  "certificates",
];
const ANALYST_ACTIONS: readonly Action[] = ["UPLOAD_BACK_BOOK", "UPLOAD_PLEDGE", "START_REVIEW"];

export const ROLE_SCREENS: Readonly<Record<Role, readonly ScreenId[]>> = {
  ANALYST: BANK_SCREENS,
  CREDIT_OFFICER: BANK_SCREENS,
  ADMIN: ["auditor"],
};

export const ROLE_ACTIONS: Readonly<Record<Role, readonly Action[]>> = {
  ANALYST: ANALYST_ACTIONS,
  CREDIT_OFFICER: [
    ...ANALYST_ACTIONS,
    "UPLOAD_RELEASE",
    "RELEASE_LOANS",
    "SUBMIT_POSITION",
    "REGISTRY_SYNC",
    "RETRY_TAPE",
  ],
  ADMIN: ["VERIFY_INTEGRITY"],
};

/** How the role is named on screen. */
export const ROLE_LABELS: Readonly<Record<Role, string>> = {
  ANALYST: "Analyst",
  CREDIT_OFFICER: "Credit officer",
  ADMIN: "Auditor",
};

export function canSee(role: Role, screen: ScreenId): boolean {
  return ROLE_SCREENS[role].includes(screen);
}

export function canDo(role: Role, action: Action): boolean {
  return ROLE_ACTIONS[role].includes(action);
}

export type TapeKind = components["schemas"]["TapeKind"];

/** The action that allows uploading each tape kind (bank_agent.yaml: RELEASE needs CREDIT_OFFICER). */
const UPLOAD_ACTION: Readonly<Record<TapeKind, Action>> = {
  BACK_BOOK: "UPLOAD_BACK_BOOK",
  PLEDGE: "UPLOAD_PLEDGE",
  RELEASE: "UPLOAD_RELEASE",
};

/** The tape kinds a role may upload, in contract order (SPEC_DECISIONS 79). */
export function uploadKindsFor(role: Role): TapeKind[] {
  return (Object.keys(UPLOAD_ACTION) as TapeKind[]).filter((kind) =>
    canDo(role, UPLOAD_ACTION[kind]),
  );
}

/** The navigation entries of a role: its screens whose page exists. */
export function navFor(role: Role): { href: string; label: string }[] {
  return ROLE_SCREENS[role]
    .map((id) => SCREENS[id])
    .filter((screen) => screen.built)
    .map(({ href, label }) => ({ href, label }));
}
