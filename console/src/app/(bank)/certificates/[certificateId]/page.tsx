import { CertificateDetailScreen } from "@/features/certificates/certificate-detail";
import { ScreenGate } from "@/features/auth/screen-gate";

export default function CertificateDetailPage() {
  return (
    <ScreenGate screen="certificates">
      <CertificateDetailScreen />
    </ScreenGate>
  );
}
