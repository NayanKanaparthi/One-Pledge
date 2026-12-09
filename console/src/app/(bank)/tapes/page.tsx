import { PageHeader, SectionHead } from "@/components/layout/page-header";
import { ScreenGate } from "@/features/auth/screen-gate";
import { TapeList } from "@/features/tapes/tape-list";
import { TAPE_LIMITS } from "@/features/tapes/upload-error";
import { UploadForm } from "@/features/tapes/upload-form";

// The Tapes screen: upload a lender file, then follow it from the list (SPEC_DECISIONS 78).
export default function TapesPage() {
  return (
    <ScreenGate screen="tapes">
      <PageHeader title="Tapes" subtitle="Upload a lender file and follow it to the registry." />
      <section aria-labelledby="upload-heading" className="op-card">
        <SectionHead
          id="upload-heading"
          title="Upload a tape"
          note={`CSV, up to ${TAPE_LIMITS}.`}
        />
        <UploadForm />
      </section>
      <section aria-labelledby="list-heading" className="mt-10">
        <SectionHead id="list-heading" title="Tape submissions" />
        <TapeList />
      </section>
    </ScreenGate>
  );
}
