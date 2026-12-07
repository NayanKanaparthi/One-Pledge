import { AlertDetailScreen } from "@/features/alerts/alert-detail";
import { ScreenGate } from "@/features/auth/screen-gate";

export default function AlertDetailPage() {
  return (
    <ScreenGate screen="alerts">
      <AlertDetailScreen />
    </ScreenGate>
  );
}
