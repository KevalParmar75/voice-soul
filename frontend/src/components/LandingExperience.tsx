"use client";

import React, { useCallback, useEffect, useRef } from "react";
import Link from "next/link";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { InstallPreviewSection } from "./InstallPreviewSection";
import { LandingHero, type VoiceState } from "./LandingHero";
import { LanguagesSection } from "./LanguagesSection";
import { ScriptWaveformCanvas } from "./ScriptWaveformCanvas";
import { StorySection } from "./StorySection";

gsap.registerPlugin(ScrollTrigger);

export function LandingExperience() {
  const voiceStateRef = useRef<VoiceState>("idle");
  const audioLevelRef = useRef<number>(0);
  const storyRef = useRef<HTMLElement | null>(null);

  const handleVoiceStateChange = useCallback((state: VoiceState) => {
    voiceStateRef.current = state;
  }, []);

  const handleAudioLevelChange = useCallback((level: number) => {
    audioLevelRef.current = level;
  }, []);

  useEffect(() => {
    const storyEl = storyRef.current;
    if (!storyEl) return;

    const prefersReduced = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;
    if (prefersReduced) return;

    const ctx = gsap.context(() => {
      const steps = gsap.utils.toArray<HTMLElement>("[data-story-step]");
      if (!steps.length) return;

      const mm = gsap.matchMedia();
      // Pin sequence cleanly on desktop/tablet; keep natural scroll stack on narrow mobile
      mm.add("(min-width: 901px)", () => {
        gsap.set(steps, { opacity: 0.28, y: 18 });
        gsap.set(steps[0], { opacity: 1, y: 0 });

        const tl = gsap.timeline({
          scrollTrigger: {
            trigger: storyEl,
            start: "top top",
            end: "+=1400",
            pin: true,
            scrub: 0.6,
            anticipatePin: 1,
          },
        });

        tl.to(steps[1], { opacity: 1, y: 0, duration: 1 }, 0.3)
          .to(steps[0], { opacity: 0.45, duration: 0.6 }, 0.3)
          .to(steps[2], { opacity: 1, y: 0, duration: 1 }, 1.2)
          .to(steps[1], { opacity: 0.45, duration: 0.6 }, 1.2);
      });

      return () => mm.revert();
    }, storyEl);

    return () => {
      ctx.revert();
    };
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
      <StorySection sectionRef={storyRef} />
      <LanguagesSection />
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
