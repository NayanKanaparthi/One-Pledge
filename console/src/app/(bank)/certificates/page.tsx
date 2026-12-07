import { Suspense } from "react";

import { LoadingState } from "@/components/state/loading-state";
import { ScreenGate } from "@/features/auth/screen-gate";
import { CertificatesScreen } from "@/features/certificates/certificates-screen";

// The search parameter is read in the browser, so Next needs a Suspense boundary around it.
export default function CertificatesPage() {
  return (
    <ScreenGate screen="certificates">
      <Suspense fallback={<LoadingState what="certificates" />}>
        <CertificatesScreen />
      </Suspense>
    </ScreenGate>
  );
}
