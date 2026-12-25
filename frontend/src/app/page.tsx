import { AppFrame } from "@/components/AppFrame";
import { LandingExperience } from "@/components/LandingExperience";
import { LegacyHashRedirect } from "@/components/LegacyHashRedirect";

export default function HomePage() {
  return (
    <AppFrame variant="surface">
      <LegacyHashRedirect />
      <LandingExperience />
    </AppFrame>
  );
}
