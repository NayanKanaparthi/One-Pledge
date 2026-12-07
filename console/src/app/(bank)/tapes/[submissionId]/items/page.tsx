import { ScreenGate } from "@/features/auth/screen-gate";
import { TapeItemsScreen } from "@/features/tapes/tape-items-screen";

export default function TapeItemsPage() {
  return (
    <ScreenGate screen="tapes">
      <TapeItemsScreen />
    </ScreenGate>
  );
}
