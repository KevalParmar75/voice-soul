import { useEffect, useRef, useState } from "react";
import { AudioLines, Play, Plus, Square } from "lucide-react";
import { ScriptWaveformCanvas } from "@/components/ScriptWaveformCanvas";
import type { VoiceState } from "@/components/LandingHero";
import { useApp } from "@/components/AppProvider";
import type { Site } from "./page";

type Props = {
  site?: Site;
  voice?: string;
  create: () => void;
  clone: () => void;
  preview?: () => Promise<string>;
};

export function StudioHero({ site, voice, create, clone, preview }: Props) {
  const { user } = useApp();
  const level = useRef(0);
  const state = useRef<VoiceState>("idle");
  const stop = useRef<() => void>(() => {});
  const [status, setStatus] = useState<VoiceState>("idle");
  const [error, setError] = useState("");
  const [cached, cache] = useState("");
  useEffect(() => () => stop.current(), []);
  async function listen() {
    if (status !== "idle") {
      stop.current();
      return;
    }
    setError("");
    let active = true;
    let frame = 0;
    let ctx: AudioContext | undefined;
    let speech: SpeechSynthesisUtterance | undefined;
    function update(next: VoiceState) {
      state.current = next;
      setStatus(next);
    }
    function end() {
      if (!active) return;
      active = false;
      cancelAnimationFrame(frame);
      if (speech) window.speechSynthesis.cancel();
      void ctx?.close();
      level.current = 0;
      update("idle");
    }
    function fail() {
      if (active) {
        setError("Audio unavailable. Try again later.");
        end();
      }
    }
    stop.current = end;
    try {
      if (!preview) {
        speech = new SpeechSynthesisUtterance(
          "Welcome to Voice Soul. I can answer questions about your website in eleven languages.",
        );
        speech.lang = "en-IN";
        speech.onend = end;
        speech.onerror = fail;
        update("speaking");
        window.speechSynthesis.speak(speech);
        return;
      }
      update("processing");
      ctx = new AudioContext();
      await ctx.resume();
      if (!active) return;
      const audio = cached || (await preview());
      if (!active) return;
      cache(audio);
      const buffer = await ctx.decodeAudioData(
        Uint8Array.from(atob(audio), (c) => c.charCodeAt(0)).buffer,
      );
      if (!active) return;
      const source = ctx.createBufferSource();
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      const samples = new Uint8Array(analyser.frequencyBinCount);
      source.buffer = buffer;
      source.connect(analyser).connect(ctx.destination);
      source.onended = end;
      source.start();
      update("speaking");
      function measure() {
        analyser.getByteFrequencyData(samples);
        level.current = Math.min(
          1,
          samples.reduce((a, b) => a + b, 0) / samples.length / 68,
        );
        frame = requestAnimationFrame(measure);
      }
      measure();
    } catch {
      fail();
    }
  }
  const label =
    status === "idle"
      ? preview
        ? "Hear voice"
        : "Browser sample"
      : status === "processing"
        ? "Cancel preview"
        : "Stop audio";
  return (
    <div className={"studioHero" + (site ? " compactHero" : "")}>
      <div className="heroCopy">
        <div className="studioBadge">
          Voice Soul Studio <span>Experimental</span>
        </div>
        <h1>
          {site ? (
            <>
              Welcome back, <em>{user?.name?.split(" ")[0] || "creator"}.</em>
            </>
          ) : (
            <>
              What if your website <em>sounded like you?</em>
            </>
          )}
        </h1>
        <p>
          {site ? (
            <>
              <strong>{site.name}</strong> · {voice} · {site.languages.length}{" "}
              {site.languages.length === 1 ? "language" : "languages"}
            </>
          ) : (
            "Start with a website or FAQ. Choose a preset voice or record your own, then test answers before adding the assistant to your site."
          )}
        </p>
        <div className="row">
          <button className="primary" onClick={create}>
            <Plus size={17} />
            Create assistant
          </button>
          <button onClick={clone}>
            <AudioLines size={17} />
            Clone my voice
          </button>
        </div>
      </div>
      <div className="heroArt">
        <button className="studioOrb" onClick={listen} aria-label={label}>
          <ScriptWaveformCanvas voiceStateRef={state} audioLevelRef={level} />
          <span>
            {status === "idle" ? (
              <Play size={23} fill="currentColor" />
            ) : (
              <Square size={20} fill="currentColor" />
            )}
          </span>
        </button>
        <div aria-live="polite">{error || label}</div>
      </div>
    </div>
  );
}
