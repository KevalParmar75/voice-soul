import React, { useEffect, useRef } from "react";
import type { VoiceState } from "./LandingHero";

export function ScriptWaveformCanvas({
  dark = false,
  voiceStateRef,
  audioLevelRef,
}: {
  dark?: boolean;
  voiceStateRef?: React.MutableRefObject<VoiceState>;
  audioLevelRef?: React.MutableRefObject<number>;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    const style = getComputedStyle(canvas);
    const gradient = ctx.createLinearGradient(36, 90, 400, 320);
    gradient.addColorStop(0, dark ? "#ffbd68" : style.getPropertyValue("--ink"));
    gradient.addColorStop(.48, dark ? "#ff8854" : style.getPropertyValue("--iris"));
    gradient.addColorStop(.69, dark ? "#f47480" : style.getPropertyValue("--peach"));
    gradient.addColorStop(1, dark ? "#a18aff" : style.getPropertyValue("--clay"));
    ctx.scale(2, 2);
    ctx.strokeStyle = gradient;
    ctx.lineWidth = dark ? 1 : 1.15;
    ctx.globalAlpha = dark ? 0.82 : 1;
    const strands = dark ? 72 : 100;
    let frame = 0;
    let last = 0;
    let phase = 0;
    let speed = 0.65;
    let volume = 0;
    let visible = true;
    const draw = (time: number) => {
      const dt = Math.min((time - last) / 1000, 0.08);
      last = time;
      const state = voiceStateRef?.current ?? "idle";
      const target = state === "idle" ? 0.65 : state === "processing" ? 1.5 : 2.4;
      speed += (target - speed) * (1 - Math.exp(-5 * dt));
      volume += (Math.min(1, audioLevelRef?.current ?? 0) - volume) * (1 - Math.exp(-12 * dt));
      phase += dt * speed;
      const twist = 0.55 + 0.14 * Math.sin(phase * 0.6);
      ctx.clearRect(0, 0, 440, 440);
      for (let i = 0; i < strands; i++) {
        const angle = i * 2 * Math.PI / strands;
        const wave = Math.sin(angle * 3 + phase);
        const radius = 123 + 20 * wave + volume * 16;
        ctx.beginPath();
        ctx.ellipse(220 + 61 * Math.cos(angle), 220 + 61 * Math.sin(angle),
          radius, 94 + 12 * Math.cos(angle * 2 - phase * 0.7), angle + twist, 0, Math.PI * 2);
        ctx.stroke();
      }
      if (visible && !reduced.matches) frame = requestAnimationFrame(draw);
    };
    const resume = () => {
      cancelAnimationFrame(frame);
      last = performance.now();
      if (visible) draw(last);
    };
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      resume();
    });
    observer.observe(canvas);
    reduced.addEventListener("change", resume);
    resume();
    return () => {
      observer.disconnect();
      reduced.removeEventListener("change", resume);
      cancelAnimationFrame(frame);
      ctx.resetTransform();
    };
  }, [audioLevelRef, voiceStateRef, dark]);

  return <canvas ref={canvasRef} width={880} height={880} aria-hidden="true" />;
}
