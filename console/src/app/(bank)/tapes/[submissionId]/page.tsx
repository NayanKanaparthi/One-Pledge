import { ScreenGate } from "@/features/auth/screen-gate";
import { TapeProgress } from "@/features/tapes/tape-progress";

export default function TapeProgressPage() {
  return (
    <ScreenGate screen="tapes">
      <TapeProgress />
    </ScreenGate>
  );
}
