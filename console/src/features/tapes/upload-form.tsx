"use client";

// The upload form (SPEC 7 scene 1; SPEC_DECISIONS 79): facility, kind, as-of date and file. The kinds
// offered come from roles.ts; the bank checks the file and the role again.
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { ErrorState } from "@/components/state/error-state";
import { LoadingState } from "@/components/state/loading-state";
import { uploadKindsFor, type TapeKind } from "@/config/roles";
import { useBankSession } from "@/features/auth/session-provider";
import { MAX_PAGE, useFacilities } from "@/features/facilities/use-facilities";

import { UploadError } from "./upload-error";
import { useTapeUpload } from "./use-tapes";

const FIELD =
  "mt-1 block w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-ring";

export function UploadForm() {
  const router = useRouter();
  const { role } = useBankSession();
  const kinds = uploadKindsFor(role);
  const facilities = useFacilities(MAX_PAGE);
  const { state, upload } = useTapeUpload();
  const [file, setFile] = useState<File | null>(null);

  if (facilities.state.status === "loading") return <LoadingState what="facilities" />;
  if (facilities.state.status === "error") return <ErrorState error={facilities.state.error} />;
  const choices = facilities.state.page.items;

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    if (!file) return;
    const id = await upload({
      facilityId: String(data.get("facility_id")),
      kind: String(data.get("kind")) as TapeKind,
      asOfDate: String(data.get("as_of_date")),
      file,
    });
    if (id) router.push(`/tapes/${id}`);
  }

  return (
    <form onSubmit={onSubmit} className="max-w-xl space-y-4" aria-label="Upload a tape">
      <label className="block text-sm font-medium">
        Facility
        <select name="facility_id" required className={FIELD} data-testid="upload-facility">
          {choices.map((f) => (
            <option key={f.facility_id} value={f.facility_id}>
              {f.code}, {f.name}
            </option>
          ))}
        </select>
      </label>
      <label className="block text-sm font-medium">
        Kind
        <select name="kind" required className={FIELD} data-testid="upload-kind">
          {kinds.map((kind) => (
            <option key={kind} value={kind}>
              {kind}
            </option>
          ))}
        </select>
      </label>
      <label className="block text-sm font-medium">
        As-of date
        <input type="date" name="as_of_date" required className={FIELD} data-testid="upload-date" />
      </label>
      <label className="block text-sm font-medium">
        Tape file (CSV)
        <input
          type="file"
          name="file"
          required
          className={FIELD}
          data-testid="upload-file"
          onChange={(event) => setFile(event.currentTarget.files?.[0] ?? null)}
        />
      </label>
      <button
        type="submit"
        disabled={state.status === "submitting" || choices.length === 0}
        className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-ring"
      >
        {state.status === "submitting" ? "Uploading" : "Upload"}
      </button>
      {state.status === "error" ? <UploadError error={state.error} /> : null}
    </form>
  );
}
