import { ScreenGate } from "@/features/auth/screen-gate";
import { TapeList } from "@/features/tapes/tape-list";
import { UploadForm } from "@/features/tapes/upload-form";

// The Tapes screen: upload a lender file, then follow it from the list (SPEC_DECISIONS 78).
export default function TapesPage() {
  return (
    <ScreenGate screen="tapes">
      <h1 className="text-2xl font-semibold tracking-tight">Tapes</h1>
      <section aria-labelledby="upload-heading" className="op-card mt-6">
        <h2 id="upload-heading" className="mb-3 text-lg font-semibold">
          Upload a tape
        </h2>
        <UploadForm />
      </section>
      <section aria-labelledby="list-heading" className="mt-10">
        <h2 id="list-heading" className="mb-3 text-lg font-semibold">
          Submissions
        </h2>
        <TapeList />
      </section>
    </ScreenGate>
  );
}
