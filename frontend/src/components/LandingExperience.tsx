"use client";

import { useCallback, useRef } from "react";
import Link from "next/link";
import { InstallPreviewSection } from "./InstallPreviewSection";
import { LandingHero, type VoiceState } from "./LandingHero";
import { LanguagesSection } from "./LanguagesSection";
import { ScriptWaveformCanvas } from "./ScriptWaveformCanvas";
import { StorySection } from "./StorySection";
import { UseCasesSection } from "./UseCasesSection";

export function LandingExperience() {
  const voiceStateRef = useRef<VoiceState>("idle");
  const audioLevelRef = useRef<number>(0);

  const handleVoiceStateChange = useCallback((state: VoiceState) => {
    voiceStateRef.current = state;
  }, []);

  const handleAudioLevelChange = useCallback((level: number) => {
    audioLevelRef.current = level;
  }, []);

  return (
    <>
      <LandingHero
        onVoiceStateChange={handleVoiceStateChange}
        onAudioLevelChange={handleAudioLevelChange}
        waveformSlot={
          <ScriptWaveformCanvas
            voiceStateRef={voiceStateRef}
            audioLevelRef={audioLevelRef}
          />
        }
      />
      <LanguagesSection />
      <StorySection />
      <UseCasesSection />
      <InstallPreviewSection />
      <section className="svw-final-cta" aria-labelledby="svw-cta-heading">
        <div className="svw-container svw-final-cta-inner">
          <h2 id="svw-cta-heading" className="svw-section-title">
            Ready to give your site a voice?
          </h2>
          <Link href="/builder" className="svw-primary-link">
            Create a widget
          </Link>
        </div>
      </section>
    </>
  );
}
