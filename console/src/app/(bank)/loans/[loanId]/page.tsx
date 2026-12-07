import { ScreenGate } from "@/features/auth/screen-gate";
import { LoanLineageScreen } from "@/features/loans/loan-lineage";

export default function LoanLineagePage() {
  return (
    <ScreenGate screen="loans">
      <LoanLineageScreen />
    </ScreenGate>
  );
}
