// A metadata tag (bank code, tape kind, match basis, token kind, event type): neutral grey, never a
// status colour (docs/layer3/DESIGN_DIRECTION.md section 3). The text is the value as returned.
import { cn } from "@/lib/utils";

export function Tag({
  value,
  testId,
  className,
}: {
  value: string;
  testId?: string;
  className?: string;
}) {
  return (
    <span
      data-testid={testId}
      className={cn(
        "inline-flex items-center rounded-md border border-hairline bg-surface px-1.5 py-0.5 font-mono text-xs text-ink-muted whitespace-nowrap",
        className,
      )}
    >
      {value}
    </span>
  );
}
