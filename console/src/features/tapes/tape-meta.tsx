// The line under a tape page's title: file name, kind, as-of date, rows and upload time, as the
// bank returned them. The test id holds the whole line.
import type { ReactNode } from "react";

import { Tag } from "@/components/status/tag";
import { formatTime } from "@/lib/format";

import type { Tape } from "./use-tapes";

export function TapeMeta({ tape, children }: { tape: Tape; children?: ReactNode }) {
  return (
    <p className="flex flex-wrap items-center gap-x-4 gap-y-2" data-testid="tape-header">
      <span className="font-mono text-base font-semibold text-ink">{tape.file_name}</span>
      <Tag value={tape.kind} />
      <span>
        As of <span className="font-mono text-ink">{tape.as_of_date}</span>
      </span>
      <span>
        <span className="font-mono text-ink">{tape.row_count}</span> rows
      </span>
      <span>
        Uploaded <span className="font-mono text-ink">{formatTime(tape.uploaded_at)}</span>
      </span>
      {children}
    </p>
  );
}
