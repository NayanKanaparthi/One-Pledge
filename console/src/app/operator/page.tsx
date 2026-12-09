// The operator page (SPEC 7 scene 6, 8.1; SPEC_DECISIONS 3, 20, 105). Outside the bank group: no bank
// session and no role from roles.ts. The server checks the httpOnly session cookie and renders the
// sign-in form or the operator screen; the key and the password hash stay on this server.
import { cookies } from "next/headers";

import { AppShell } from "@/components/layout/app-shell";
import { OperatorLogin, OperatorSignOut } from "@/features/ledger/operator-login";
import { OperatorScreen } from "@/features/ledger/operator-screen";
import { SESSION_COOKIE, operatorSettings, verifySession } from "@/lib/operator/session";

export const dynamic = "force-dynamic";

export default async function OperatorPage() {
  const settings = operatorSettings();
  const value = (await cookies()).get(SESSION_COOKIE)?.value;
  const signedIn = settings !== null && verifySession(value, settings.sessionSecret);
  return (
    <AppShell
      nav={[]}
      context="OnePledge operator"
      headerAction={signedIn ? <OperatorSignOut /> : undefined}
    >
      {settings === null ? (
        <p role="alert" className="text-sm" data-testid="operator-not-configured">
          The operator login is not configured on this console.
        </p>
      ) : signedIn ? (
        <OperatorScreen />
      ) : (
        <OperatorLogin />
      )}
    </AppShell>
  );
}
