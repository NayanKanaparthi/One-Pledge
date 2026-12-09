import { Suspense } from "react";

import { LoadingState } from "@/components/state/loading-state";
import { ScreenGate } from "@/features/auth/screen-gate";
import { LoansScreen } from "@/features/loans/loans-screen";

// The filters are read from the URL in the browser, so Next needs a Suspense boundary around them.
export default function LoansPage() {
  return (
    <ScreenGate screen="loans">
      <Suspense fallback={<LoadingState what="loans" />}>
        <LoansScreen />
      </Suspense>
    </ScreenGate>
  );
}
