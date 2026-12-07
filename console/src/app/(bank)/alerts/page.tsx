import { AlertsScreen } from "@/features/alerts/alerts-screen";
import { ScreenGate } from "@/features/auth/screen-gate";

export default function AlertsPage() {
  return (
    <ScreenGate screen="alerts">
      <AlertsScreen />
    </ScreenGate>
  );
}
