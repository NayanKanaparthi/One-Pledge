// Answers of the console's operator and registry routes (SPEC_DECISIONS 20, 105): the contract's
// error shape with a fixed sentence, never a stack trace, URL, key or request value; and the gate
// that every registry route except the Auditor headers route runs first.
import { randomUUID } from "node:crypto";

import type { RegistryAnswer } from "@/lib/api/registry-server";

import { operatorSettings, sessionFromRequest, verifySession } from "./session";

export const NO_STORE = { "Cache-Control": "no-store" };

export interface RouteError {
  code: string;
  message: string;
  request_id: string;
}

export function errorResponse(
  status: number,
  code: string,
  message: string,
  requestId: string = randomUUID(),
): Response {
  const error: RouteError = { code, message, request_id: requestId };
  return Response.json({ error }, { status, headers: NO_STORE });
}

export const notConfigured = () =>
  errorResponse(
    503,
    "SERVICE_UNAVAILABLE",
    "The operator login is not configured on this console.",
  );

/**
 * A registry read as the route's answer: 200 with the data; otherwise 502, with the registry's own
 * code, message and request id when it sent them (fixed sentences, `registry.yaml` ErrorResponse),
 * so a registry 401 is never mistaken for the operator's session ending.
 */
export function fromRegistry<Data>(answer: RegistryAnswer<Data>): Response {
  if (answer.ok) return Response.json(answer.data, { headers: NO_STORE });
  if ("missing" in answer) {
    return answer.missing === "settings"
      ? errorResponse(503, "SERVICE_UNAVAILABLE", "The registry is not configured on this console.")
      : errorResponse(502, "SERVICE_UNAVAILABLE", "The registry did not answer.");
  }
  if (answer.error) {
    const { code, message, request_id } = answer.error;
    return errorResponse(502, code, message, request_id);
  }
  return errorResponse(502, "SERVICE_UNAVAILABLE", `The registry answered HTTP ${answer.status}.`);
}

/** Null when the request carries a valid operator session; otherwise the 401 or 503 to answer. */
export function requireOperator(request: Request): Response | null {
  const settings = operatorSettings();
  if (!settings) return notConfigured();
  if (verifySession(sessionFromRequest(request), settings.sessionSecret)) return null;
  return errorResponse(401, "UNAUTHENTICATED", "Sign in as the operator first.");
}
