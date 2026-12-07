// A local check's evidence as the bank returned it (SPEC_DECISIONS 95), shown as tidy key-value
// pairs when it is a flat object (DESIGN_DIRECTION 4.5). Each value is printed as JSON text,
// unchanged; anything nested falls back to the whole object as JSON. The console reads nothing in it.

function isFlat(evidence: unknown): evidence is Record<string, unknown> {
  return (
    typeof evidence === "object" &&
    evidence !== null &&
    !Array.isArray(evidence) &&
    Object.values(evidence).every((v) => v === null || typeof v !== "object")
  );
}

export function CheckEvidence({ evidence, label }: { evidence: unknown; label: string }) {
  if (isFlat(evidence) && Object.keys(evidence).length > 0) {
    return (
      <dl
        aria-label={label}
        className="mt-2 grid grid-cols-[max-content_minmax(0,1fr)] gap-x-4 gap-y-1 rounded-lg bg-muted px-3 py-2 font-mono text-xs"
        data-testid="check-evidence"
      >
        {Object.entries(evidence).map(([key, value]) => (
          <div key={key} className="contents">
            <dt className="text-muted-foreground">{key}</dt>
            <dd className="break-all">{JSON.stringify(value)}</dd>
          </div>
        ))}
      </dl>
    );
  }
  return (
    <pre
      tabIndex={0}
      aria-label={label}
      className="mt-2 max-h-48 overflow-auto rounded-lg bg-muted p-2 text-xs"
      data-testid="check-evidence"
    >
      {JSON.stringify(evidence, null, 2)}
    </pre>
  );
}
