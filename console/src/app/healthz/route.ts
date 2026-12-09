// The console's health page (SPEC 4.3; SPEC_DECISIONS 67). infra/scripts/health.sh and the Compose
// health check call it. It needs no login and reads no secret; a later sign-in gate must leave it
// open, or health.sh sees the redirect and fails.
export const dynamic = "force-dynamic";

export function GET(): Response {
  return Response.json(
    { status: "ok", service: "console" },
    { status: 200, headers: { "Cache-Control": "no-store" } },
  );
}
