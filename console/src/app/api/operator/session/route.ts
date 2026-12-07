// The operator's sign-in and sign-out (SPEC 6.2, 8.1; SPEC_DECISIONS 20, 104, 105). POST checks the
// typed password against the scrypt hash this server holds and sets the httpOnly, SameSite=Strict
// session cookie; DELETE clears it. The password is never logged, stored or echoed.
import {
  createSession,
  operatorSettings,
  sessionCookie,
  verifyPassword,
} from "@/lib/operator/session";
import { NO_STORE, errorResponse, notConfigured } from "@/lib/operator/responses";

export const dynamic = "force-dynamic";

/** A browser sends Origin on a POST; one from another site is refused before any check. */
function foreignOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  const host = request.headers.get("host");
  if (origin === null) return false;
  try {
    return host === null || new URL(origin).host !== host;
  } catch {
    return true;
  }
}

async function typedPassword(request: Request): Promise<string | null> {
  try {
    const body: unknown = await request.json();
    if (typeof body !== "object" || body === null) return null;
    const password = (body as { password?: unknown }).password;
    return typeof password === "string" && password.length > 0 && password.length <= 256
      ? password
      : null;
  } catch {
    return null;
  }
}

export async function POST(request: Request): Promise<Response> {
  if (foreignOrigin(request)) {
    return errorResponse(403, "FORBIDDEN", "Sign in from the console's own page.");
  }
  const settings = operatorSettings();
  if (!settings) return notConfigured();
  const password = await typedPassword(request);
  if (password === null) return errorResponse(422, "VALIDATION_ERROR", "Type the password.");
  if (!(await verifyPassword(password, settings.passwordHash))) {
    return errorResponse(401, "UNAUTHENTICATED", "The password is not correct.");
  }
  return new Response(null, {
    status: 204,
    headers: { ...NO_STORE, "Set-Cookie": sessionCookie(createSession(settings.sessionSecret)) },
  });
}

export function DELETE(): Response {
  return new Response(null, {
    status: 204,
    headers: { ...NO_STORE, "Set-Cookie": sessionCookie("", 0) },
  });
}
