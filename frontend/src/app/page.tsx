import { AppFrame } from "@/components/AppFrame";
import { GettingStartedSection } from "@/components/GettingStartedSection";
import { HeroSection } from "@/components/HeroSection";
import { WidgetBuilder } from "@/components/WidgetBuilder";

export default function HomePage() {
  return (
    <AppFrame variant="surface">
      <main className="home-page">
        <HeroSection />
        <WidgetBuilder />
        <GettingStartedSection />
      </main>
    </AppFrame>
  );
}
