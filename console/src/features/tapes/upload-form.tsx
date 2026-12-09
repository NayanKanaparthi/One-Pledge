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

import { FIELD, LABEL, PRIMARY_BUTTON } from "@/components/ui/controls";

import { FileDrop } from "./file-drop";
import { UploadError } from "./upload-error";
import { useTapeUpload } from "./use-tapes";
import { cn } from "@/lib/utils";

const SELECT = cn(FIELD, "mt-2");

export function UploadForm() {
  const router = useRouter();
  const { role } = useBankSession();
  const kinds = uploadKindsFor(role);
  const facilities = useFacilities(MAX_PAGE);
  const { state, upload } = useTapeUpload();
  const [file, setFile] = useState<File | null>(null);
  // No default: the analyst chooses both, so a left-over default never uploads (SPEC_DECISIONS 96).
  const [facilityId, setFacilityId] = useState("");
  const [kind, setKind] = useState<TapeKind | "">("");

  if (facilities.state.status === "loading") return <LoadingState what="facilities" />;
  if (facilities.state.status === "error") return <ErrorState error={facilities.state.error} />;
  const choices = facilities.state.page.items;
  const chosen = facilityId !== "" && kind !== "";

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    if (!file || facilityId === "" || kind === "") return;
    const id = await upload({
      facilityId,
      kind,
      asOfDate: String(data.get("as_of_date")),
      file,
    });
    if (id) router.push(`/tapes/${id}`);
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-5" aria-label="Upload a tape">
      <div className="grid gap-4 md:grid-cols-3">
        <label className={LABEL}>
          Facility
          <select
            name="facility_id"
            required
            className={SELECT}
            data-testid="upload-facility"
            value={facilityId}
            onChange={(event) => setFacilityId(event.target.value)}
          >
            <option value="" disabled>
              Choose a facility
            </option>
            {choices.map((f) => (
              <option key={f.facility_id} value={f.facility_id}>
                {f.code}, {f.name}
              </option>
            ))}
          </select>
        </label>
        <label className={LABEL}>
          Kind
          <select
            name="kind"
            required
            className={SELECT}
            data-testid="upload-kind"
            value={kind}
            onChange={(event) => setKind(kinds.find((k) => k === event.target.value) ?? "")}
          >
            <option value="" disabled>
              Choose a kind
            </option>
            {kinds.map((k) => (
              <option key={k} value={k}>
                {k}
              </option>
            ))}
          </select>
        </label>
        <label className={LABEL}>
          As-of date
          <input
            type="date"
            name="as_of_date"
            required
            className={SELECT}
            data-testid="upload-date"
          />
        </label>
      </div>
      <FileDrop file={file} onFile={setFile} />
      <div className="flex flex-wrap items-center gap-4">
        <button
          type="submit"
          disabled={state.status === "submitting" || choices.length === 0 || !chosen}
          data-testid="upload-submit"
          className={PRIMARY_BUTTON}
        >
          {state.status === "submitting" ? "Uploading" : "Upload tape"}
        </button>
        {!chosen ? (
          <p className="text-sm leading-5 text-ink-2">Choose a facility and a kind to upload.</p>
        ) : null}
      </div>
      {state.status === "error" ? <UploadError error={state.error} /> : null}
    </form>
  );
}
