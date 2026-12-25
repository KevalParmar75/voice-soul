"use client";

import React, { useEffect, useRef } from "react";
import type { VoiceState } from "./LandingHero";

type WordEntry = {
  text: string;
  lang: string;
  fillGlyph: string;
};

// "Voice" in English + 9 Indian languages, rendered as a giant ASCII character matrix
const WORDS: WordEntry[] = [
  { text: "VOICE", lang: "en", fillGlyph: "A" },
  { text: "आवाज़", lang: "hi", fillGlyph: "अ" },
  { text: "અવાજ", lang: "gu", fillGlyph: "અ" },
  { text: "குரல்", lang: "ta", fillGlyph: "அ" },
  { text: "గొంతు", lang: "te", fillGlyph: "అ" },
  { text: "ಧ್ವನಿ", lang: "kn", fillGlyph: "ಅ" },
  { text: "কণ্ঠ", lang: "bn", fillGlyph: "অ" },
  { text: "ശബ്ദം", lang: "ml", fillGlyph: "അ" },
  { text: "आवाज", lang: "mr", fillGlyph: "आ" },
  { text: "ਆਵਾਜ਼", lang: "pa", fillGlyph: "ਅ" },
];

const LANG_FONT_VAR: Record<string, string> = {
  en: "--font-anek-latin",
  hi: "--font-anek-devanagari",
  mr: "--font-anek-devanagari",
  gu: "--font-anek-gujarati",
  ta: "--font-anek-tamil",
  te: "--font-anek-telugu",
  kn: "--font-anek-kannada",
  bn: "--font-anek-bangla",
  ml: "--font-anek-malayalam",
  pa: "--font-anek-gurmukhi",
};

const ASCII_RAMP = [":", "+", "×", "#"];

type Dot = {
  x: number;
  y: number;
  tx: number;
  ty: number;
  sx: number;
  sy: number;
  delay: number;
  seed: number;
};

export function ScriptWaveformCanvas({
  voiceStateRef,
  audioLevelRef,
}: {
  voiceStateRef?: React.MutableRefObject<VoiceState>;
  audioLevelRef?: React.MutableRefObject<number>;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    void voiceStateRef;
    void audioLevelRef;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const offscreen = document.createElement("canvas");
    const offCtx = offscreen.getContext("2d", { willReadFrequently: true });
    if (!offCtx) return;

    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    let rafId: number | null = null;
    let isVisible = true;
    let isTabVisible = !document.hidden;
    let scrollY = window.scrollY;
    let width = 0;
    let height = 0;

    let wordIndex = 0;
    let phaseStart = performance.now();
    const HOLD_MS = 2800;
    const MORPH_MS = 950;
    let dots: Dot[] = [];
    let currentWord = WORDS[0];

    function sampleWordPoints(entry: WordEntry): Array<{ x: number; y: number }> {
      if (!offCtx || width === 0 || height === 0) return [];
      const isMobile = width < 640;
      const sampleW = Math.max(120, Math.floor(width));
      const sampleH = Math.max(120, Math.floor(height));
      offscreen.width = sampleW;
      offscreen.height = sampleH;
      offCtx.clearRect(0, 0, sampleW, sampleH);

      // Fit one giant word cleanly across the hero width
      const styles = getComputedStyle(document.documentElement);
      const varName = LANG_FONT_VAR[entry.lang] || "--font-anek-latin";
      const resolvedFont = styles.getPropertyValue(varName).trim();
      const fontFamily = resolvedFont
        ? `${resolvedFont}, system-ui, sans-serif`
        : "system-ui, sans-serif";
      const isLatin = entry.lang === "en";
      const targetWidth = sampleW * (isMobile ? 0.92 : 0.88);
      let fontSize = Math.floor(Math.min(sampleW * (isLatin ? 0.30 : 0.25), sampleH * 0.62));
      offCtx.font = `700 ${fontSize}px ${fontFamily}`;
      const measured = offCtx.measureText(entry.text).width;
      if (measured > 0 && measured > targetWidth) {
        fontSize = Math.max(48, Math.floor(fontSize * (targetWidth / measured)));
      } else if (measured > 0 && measured < targetWidth * 0.7) {
        fontSize = Math.min(
          Math.floor(sampleH * 0.64),
          Math.floor(fontSize * ((targetWidth * 0.86) / measured))
        );
      }

      offCtx.font = `700 ${fontSize}px ${fontFamily}`;
      offCtx.textAlign = "center";
      offCtx.textBaseline = "middle";
      offCtx.fillStyle = "#ffffff";
      offCtx.fillText(entry.text, sampleW / 2, sampleH * 0.5);

      const img = offCtx.getImageData(0, 0, sampleW, sampleH).data;
      const step = isMobile ? 7 : 10;
      const pts: Array<{ x: number; y: number }> = [];

      for (let y = 0; y < sampleH; y += step) {
        for (let x = 0; x < sampleW; x += step) {
          const alpha = img[(y * sampleW + x) * 4 + 3];
          if (alpha > 90) {
            pts.push({ x, y });
          }
        }
      }
      return pts;
    }

    function morphToWord(nextIndex: number, instant = false) {
      wordIndex = nextIndex % WORDS.length;
      currentWord = WORDS[wordIndex];
      const targets = sampleWordPoints(currentWord);
      if (!targets.length) return;

      const count = targets.length;
      const nextDots: Dot[] = new Array(count);

      for (let i = 0; i < count; i++) {
        const tgt = targets[i];
        const prev = dots.length > 0 ? dots[i % dots.length] : null;
        const startX = instant || !prev ? tgt.x : prev.x;
        const startY = instant || !prev ? tgt.y : prev.y;
        const seed = (i * 37 + wordIndex * 97) % 1000;
        nextDots[i] = {
          x: startX,
          y: startY,
          sx: startX,
          sy: startY,
          tx: tgt.x,
          ty: tgt.y,
          delay: (seed / 1000) * 0.28,
          seed,
        };
      }
      dots = nextDots;
      phaseStart = performance.now();
    }

    function easeInOutCubic(x: number): number {
      return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
    }

    function measure() {
      if (!canvas || !ctx) return;
      const rect = canvas.parentElement?.getBoundingClientRect();
      width = Math.max(1, Math.floor(rect?.width || window.innerWidth));
      height = Math.max(1, Math.floor(rect?.height || 640));
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      morphToWord(wordIndex, true);
      drawFrame(performance.now());
    }

    function drawFrame(now: number) {
      if (!ctx) return;
      ctx.clearRect(0, 0, width, height);

      const isLight =
        document.documentElement.getAttribute("data-svw-mode") === "light";
      const isMobile = width < 640;
      // Rich indigo on light mode, soft moonlit periwinkle on dark mode + crisp saffron glints
      const neutralRgb = isLight ? "56, 50, 118" : "168, 164, 224";
      const saffronRgb = isLight ? "209, 88, 0" : "255, 138, 42";

      const elapsed = now - phaseStart;
      const morphProgress = reducedMotion
        ? 1
        : Math.min(1, elapsed / MORPH_MS);

      const cellFont = isMobile ? 9 : 11;
      const rootStyles = getComputedStyle(document.documentElement);
      const resolvedMono =
        rootStyles.getPropertyValue("--font-mono").trim() ||
        "ui-monospace, SFMono-Regular, monospace";
      const scriptVar = LANG_FONT_VAR[currentWord.lang] || "--font-anek-latin";
      const resolvedScript =
        rootStyles.getPropertyValue(scriptVar).trim() || "system-ui, sans-serif";
      const monoFontStr = `700 ${cellFont}px ${resolvedMono}, ui-monospace, monospace`;
      const sansFontStr = `600 ${cellFont + 1}px ${resolvedScript}, system-ui, sans-serif`;
      ctx.font = monoFontStr;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";

      const parallaxY = reducedMotion ? 0 : scrollY * -0.1;
      const t = now * 0.001;

      for (let i = 0; i < dots.length; i++) {
        const d = dots[i];
        let localP = 1;
        if (morphProgress < 1) {
          localP = Math.max(
            0,
            Math.min(1, (morphProgress - d.delay) / (1 - 0.28))
          );
          localP = easeInOutCubic(localP);
        }

        const x = d.sx + (d.tx - d.sx) * localP;
        const y = d.sy + (d.ty - d.sy) * localP + parallaxY;
        d.x = x;
        d.y = y - parallaxY;

        // Subtle shimmer wave traveling horizontally across the giant word
        const shimmer =
          0.5 + 0.5 * Math.sin(x * 0.015 - t * 1.4 + d.seed * 0.02);

        // Gently soften dots right behind the center headline & subtitle so text stays razor-sharp
        const subDx = (x - width * 0.5) / Math.max(220, width * 0.24);
        const subDy = (y - height * 0.50) / Math.max(54, height * 0.085);
        const inSubtitle = Math.sqrt(subDx * subDx + subDy * subDy);
        const textFade = Math.max(0.24, Math.min(1, (inSubtitle - 0.55) / 0.7));

        const baseAlpha = isLight ? 0.52 : 0.42;
        const isGlint = shimmer > 0.88 && d.seed % 4 === 0;
        const alpha =
          baseAlpha *
          textFade *
          (0.65 + 0.55 * shimmer) *
          (isGlint ? 1.4 : 1);

        let glyph: string;
        if (d.seed % 9 === 0) {
          ctx.font = sansFontStr;
          glyph = currentWord.fillGlyph;
        } else {
          ctx.font = monoFontStr;
          const rampIdx = Math.min(
            ASCII_RAMP.length - 1,
            Math.floor(shimmer * ASCII_RAMP.length)
          );
          glyph = ASCII_RAMP[rampIdx];
        }

        ctx.fillStyle = `rgba(${isGlint ? saffronRgb : neutralRgb}, ${Math.min(
          0.78,
          alpha
        ).toFixed(3)})`;
        ctx.fillText(glyph, x, y);
      }
    }

    function loop(now: number) {
      if (!isVisible || !isTabVisible || reducedMotion) {
        rafId = null;
        return;
      }

      if (now - phaseStart >= MORPH_MS + HOLD_MS) {
        morphToWord(wordIndex + 1, false);
      }

      drawFrame(now);
      rafId = requestAnimationFrame(loop);
    }

    function syncLoop() {
      if (reducedMotion) {
        drawFrame(performance.now());
        return;
      }
      if (isVisible && isTabVisible && rafId === null) {
        rafId = requestAnimationFrame(loop);
      } else if ((!isVisible || !isTabVisible) && rafId !== null) {
        cancelAnimationFrame(rafId);
        rafId = null;
      }
    }

    const onScroll = () => {
      scrollY = window.scrollY;
      if (reducedMotion) return;
      if (rafId === null && isVisible && isTabVisible) {
        drawFrame(performance.now());
      }
    };

    const onVisibility = () => {
      isTabVisible = !document.hidden;
      if (isTabVisible) phaseStart = performance.now();
      syncLoop();
    };

    const observer = new IntersectionObserver(
      (entries) => {
        isVisible = Boolean(entries[0]?.isIntersecting);
        syncLoop();
      },
      { threshold: 0.02 }
    );
    observer.observe(canvas);

    measure();
    // Re-sample once web fonts finish loading so Indic glyphs render with crisp Anek geometry
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => {
        morphToWord(wordIndex, true);
        drawFrame(performance.now());
      });
    }

    const modeObs = new MutationObserver(() => {
      drawFrame(performance.now());
    });
    modeObs.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-svw-mode"],
    });

    const resizeObs = new ResizeObserver(measure);
    if (canvas.parentElement) resizeObs.observe(canvas.parentElement);
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", onScroll, { passive: true });
    document.addEventListener("visibilitychange", onVisibility);
    syncLoop();

    return () => {
      if (rafId !== null) cancelAnimationFrame(rafId);
      observer.disconnect();
      modeObs.disconnect();
      resizeObs.disconnect();
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [voiceStateRef, audioLevelRef]);

  return (
    <canvas
      ref={canvasRef}
      className="svw-waveform-canvas"
      aria-hidden="true"
    />
  );
}
