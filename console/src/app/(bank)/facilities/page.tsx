import { ScreenGate } from "@/features/auth/screen-gate";
import { FacilitiesView } from "@/features/facilities/facilities-view";

export default function FacilitiesPage() {
  return (
    <ScreenGate screen="facilities">
      <FacilitiesView />
    </ScreenGate>
  );
}
