import { ScreenGate } from "@/features/auth/screen-gate";
import { AuditorScreen } from "@/features/integrity/auditor-screen";

export default function AuditorPage() {
  return (
    <ScreenGate screen="auditor">
      <AuditorScreen />
    </ScreenGate>
  );
}
