"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AudioLines, Check, Copy, Mic, Square, Volume2 } from "lucide-react";
import Aurora from "./Aurora";
import { API_URL, useApp } from "./AppProvider";

export type VoiceState = "idle" | "listening" | "processing" | "speaking";

type HistoryTurn = {
  role: "user" | "assistant";
  content: string;
  language_code?: string;
};

const MAX_RECORDING_MS = 30000;
const MAX_HISTORY_TURNS = 6;
const MIME_CANDIDATES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/mp4",
];

function pickRecorderMimeType(): string | undefined {
  if (
    typeof MediaRecorder === "undefined" ||
    typeof MediaRecorder.isTypeSupported !== "function"
  ) {
    return undefined;
  }
  for (const candidate of MIME_CANDIDATES) {
    if (MediaRecorder.isTypeSupported(candidate)) {
      return candidate;
    }
  }
  return undefined;
}

function audioExtensionForMime(mimeType: string): string {
  return mimeType.toLowerCase().includes("mp4") ? "mp4" : "webm";
}

export function LandingHero({
  waveformSlot,
  onVoiceStateChange,
  onAudioLevelChange,
}: {
  waveformSlot?: React.ReactNode;
  onVoiceStateChange?: (state: VoiceState) => void;
  onAudioLevelChange?: (level: number) => void;
}) {
  const { colorMode } = useApp();
  const dark = colorMode === "dark";
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [statusText, setStatusText] = useState<string>(
    "Try asking, “How do I clone my voice?”"
  );
  const [errorText, setErrorText] = useState<string>("");
  const [transcript, setTranscript] = useState<string>("");
  const [answer, setAnswer] = useState<string>("");
  const [copyStatus, setCopyStatus] = useState("Copy");

  async function copyAnswer() {
    try {
      await navigator.clipboard.writeText(answer);
      setCopyStatus("Copied");
    } catch {
      setCopyStatus("Select text to copy");
    }
  }

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const maxTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const historyRef = useRef<HistoryTurn[]>([]);
  const mountedRef = useRef(true);

  const updateState = useCallback(
    (next: VoiceState) => {
      if (!mountedRef.current) return;
      setVoiceState(next);
      onVoiceStateChange?.(next);
    },
    [onVoiceStateChange]
  );

  const clearMaxTimer = useCallback(() => {
    if (maxTimerRef.current !== null) {
      clearTimeout(maxTimerRef.current);
      maxTimerRef.current = null;
    }
  }, []);

  const stopMeter = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    onAudioLevelChange?.(0);
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
  }, [onAudioLevelChange]);

  const stopMedia = useCallback(() => {
    clearMaxTimer();
    stopMeter();
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, [clearMaxTimer, stopMeter]);

  const stopAudio = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.onended = null;
      audioRef.current.onerror = null;
      audioRef.current.pause();
      audioRef.current = null;
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    function endSession() {
      historyRef.current = [];
      mountedRef.current = false;
      if (abortRef.current) {
        abortRef.current.abort();
        abortRef.current = null;
      }
      if (recorderRef.current) {
        recorderRef.current.onstop = null;
        recorderRef.current.ondataavailable = null;
        recorderRef.current.onerror = null;
        try {
          recorderRef.current.stop();
        } catch {
          // ignore cleanup errors
        }
      }
      recorderRef.current = null;
      stopMedia();
      stopAudio();
      onVoiceStateChange?.("idle");
    }
    window.addEventListener("pagehide", endSession);
    return () => {
      window.removeEventListener("pagehide", endSession);
      endSession();
    };
  }, [stopAudio, stopMedia, onVoiceStateChange]);

  function startMicMeter(stream: MediaStream) {
    if (!onAudioLevelChange) return;
    try {
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);

      const tick = () => {
        analyser.getByteFrequencyData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) sum += data[i];
        const normalized = Math.min(1, sum / (data.length * 100));
        onAudioLevelChange(normalized);
        rafRef.current = requestAnimationFrame(tick);
      };
      rafRef.current = requestAnimationFrame(tick);
    } catch {
      // meter is purely visual
    }
  }

  function startPlaybackMeter(audio: HTMLAudioElement) {
    if (!onAudioLevelChange) return;
    try {
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaElementSource(audio);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyser.connect(ctx.destination);
      const data = new Uint8Array(analyser.frequencyBinCount);

      const tick = () => {
        analyser.getByteFrequencyData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) sum += data[i];
        const normalized = Math.min(1, sum / (data.length * 90));
        onAudioLevelChange(normalized);
        rafRef.current = requestAnimationFrame(tick);
      };
      rafRef.current = requestAnimationFrame(tick);
    } catch {
      // fallback gentle pulse driven by speaking state on canvas
    }
  }

  function pushHistory(role: "user" | "assistant", content: string, lang?: string) {
    const clean = content.trim();
    if (!clean) return;
    const entry: HistoryTurn = { role, content: clean.slice(0, 500) };
    if (lang && lang !== "unknown") {
      entry.language_code = lang;
    }
    historyRef.current = [...historyRef.current, entry].slice(-MAX_HISTORY_TURNS);
  }

  async function sendAudio(blob: Blob, ext: string) {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    stopAudio();

    const controller = new AbortController();
    abortRef.current = controller;

    updateState("processing");
    setStatusText("Listening understood — thinking...");
    setErrorText("");

    try {
      const fd = new FormData();
      fd.append("site_id", "voice-soul");
      fd.append("language_code", "unknown");
      fd.append("audio", blob, `hero-voice.${ext}`);
      if (historyRef.current.length > 0) {
        fd.append(
          "conversation_history",
          JSON.stringify(historyRef.current.slice(-MAX_HISTORY_TURNS))
        );
      }

      const res = await fetch(`${API_URL}/api/voice-ask`, {
        method: "POST",
        body: fd,
        signal: controller.signal,
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server returned ${res.status}`);
      }

      const data = await res.json();
      if (!mountedRef.current || abortRef.current !== controller) return;
      abortRef.current = null;

      const userText = data.transcript || "";
      const answerText = data.answer || "";
      setTranscript(userText);
      setAnswer(answerText);
      setCopyStatus("Copy");

      const resolvedLang = data.language_code || undefined;
      if (userText) pushHistory("user", userText, resolvedLang);
      if (answerText) pushHistory("assistant", answerText, resolvedLang);

      if (data.audio_base64) {
        try {
          const audio = new Audio(`data:audio/wav;base64,${data.audio_base64}`);
          audioRef.current = audio;
          updateState("speaking");
          setStatusText("Speaking reply...");
          startPlaybackMeter(audio);
          audio.onended = () => {
            if (audioRef.current !== audio) return;
            audioRef.current = null;
            stopMeter();
            updateState("idle");
            setStatusText("Tap the mic to ask another question.");
          };
          audio.onerror = () => {
            if (audioRef.current !== audio) return;
            audioRef.current = null;
            stopMeter();
            updateState("idle");
            setStatusText("Reply ready above (audio playback unavailable).");
          };
          await audio.play().catch(() => {
            if (audioRef.current !== audio) return;
            audioRef.current = null;
            stopMeter();
            updateState("idle");
            setStatusText("Reply ready above (browser blocked audio playback).");
          });
        } catch {
          stopAudio();
          stopMeter();
          updateState("idle");
          setStatusText("Reply ready above (audio playback unavailable).");
        }
      } else {
        updateState("idle");
        setStatusText("Reply ready above.");
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      if (!mountedRef.current) return;
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      stopMeter();
      updateState("idle");
      setStatusText("");
      setErrorText(
        err instanceof Error
          ? `Could not reach Voice Soul: ${err.message}`
          : "Could not reach Voice Soul. Please try again."
      );
    }
  }

  async function handleMicClick() {
    setErrorText("");

    if (voiceState === "speaking") {
      stopAudio();
      stopMeter();
      updateState("idle");
      setStatusText("Tap the mic to ask another question.");
      return;
    }

    if (voiceState === "listening") {
      clearMaxTimer();
      try {
        recorderRef.current?.stop();
      } catch {
        stopMedia();
        updateState("idle");
        setErrorText("Could not stop recording cleanly. Please try again.");
      }
      return;
    }

    if (voiceState === "processing") return;

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      setErrorText(
        "Microphone access isn't supported in this browser. Try the Live Demo page to type instead."
      );
      return;
    }

    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    stopAudio();

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mountedRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      streamRef.current = stream;
      chunksRef.current = [];

      const chosenMime = pickRecorderMimeType();
      const recorder = chosenMime
        ? new MediaRecorder(stream, { mimeType: chosenMime })
        : new MediaRecorder(stream);
      recorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onerror = () => {
        stopMedia();
        recorderRef.current = null;
        updateState("idle");
        setErrorText("Recording failed. Please try again.");
      };

      recorder.onstop = () => {
        const effectiveMime =
          recorder.mimeType || chosenMime || "audio/webm";
        const ext = audioExtensionForMime(effectiveMime);
        const blob = new Blob(chunksRef.current, { type: effectiveMime });
        chunksRef.current = [];
        recorderRef.current = null;
        stopMedia();
        if (!mountedRef.current) return;
        if (blob.size < 200) {
          updateState("idle");
          setErrorText("No audio captured. Please tap the mic and speak clearly.");
          return;
        }
        sendAudio(blob, ext);
      };

      recorder.start();
      updateState("listening");
      setStatusText("Listening (max 30s)... tap again to send.");
      startMicMeter(stream);

      maxTimerRef.current = setTimeout(() => {
        if (recorderRef.current && recorderRef.current.state === "recording") {
          setStatusText("30s limit reached — sending audio...");
          try {
            recorderRef.current.stop();
          } catch {
            stopMedia();
            updateState("idle");
          }
        }
      }, MAX_RECORDING_MS);
    } catch (err) {
      stopMedia();
      updateState("idle");
      const name = err instanceof DOMException ? err.name : "";
      if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        setErrorText(
          "Microphone permission was denied. Allow mic access in your browser settings or type on the Live Demo page."
        );
      } else if (name === "NotFoundError") {
        setErrorText(
          "No microphone was found on this device. You can type a question on the Live Demo page."
        );
      } else {
        setErrorText("Could not start your microphone. Please try again.");
      }
    }
  }

  const buttonLabel =
    voiceState === "listening"
      ? "Stop recording and send"
      : voiceState === "speaking"
      ? "Stop playback"
      : voiceState === "processing"
      ? "Processing question"
      : "Ask Voice Soul by voice";

  return (
    <section className="svw-hero" aria-label="Voice demo hero">
      <Aurora
        colorStops={dark
          ? ["#3333CC", "#888DE7", "#EE7944"]
          : ["#FF8824", "#F8750B", "#FA7409"]}
        amplitude={1}
        blend={0.5}
        height={0.45}
        speed={1}
        glow={0.6}
        intro={false}
        opacity={dark ? 0.58 : 1}
        lightMode={!dark}
      />
      <div className="svw-hero-glass" aria-hidden="true" />
      <div className="svw-container svw-hero-inner">
        <div className="svw-intro">
          <h1 className="svw-hero-title">Give your website <span>a voice.</span></h1>
          <p className="svw-hero-sub">
            Visitors ask questions in their own language and hear answers drawn from your website.
          </p>
          <div className="svw-actions">
            <Link href="/builder" className="svw-primary-link">Create a widget</Link>
            <Link href="/demo">Explore the demo</Link>
          </div>
          <small>Powered by Sarvam AI</small>
        </div>
        <div className="svw-hero-mic-wrap">
          <div className="svw-dial">
            {waveformSlot}
          <button
            type="button"
            data-hero-mic
            className={`svw-mic-btn svw-mic-btn--${voiceState}`}
            onClick={handleMicClick}
            disabled={voiceState === "processing"}
            aria-label={buttonLabel}
          >
            {voiceState === "listening" ? (
              <Square size={30} strokeWidth={2.2} aria-hidden="true" />
            ) : voiceState === "speaking" ? (
              <Volume2 size={32} strokeWidth={2.2} aria-hidden="true" />
            ) : (
              <Mic size={32} strokeWidth={2.2} aria-hidden="true" />
            )}
          </button>
          </div>
          <p className="svw-hero-status" role="status" aria-live="polite">
            {errorText ? (
              <span className="svw-hero-error">{errorText}</span>
            ) : (
              statusText
            )}
          </p>
        </div>

        {(transcript || answer) && (
          <section className="svw-hero-reply" aria-label="Voice conversation" aria-live="polite">
            {transcript && (
              <div className="svw-transcript">
                <div className="svw-reply-heading"><Mic size={16} aria-hidden />You asked</div>
                <p dir="auto">{transcript}</p>
              </div>
            )}
            {answer && (
              <div className="svw-answer">
                <div className="svw-reply-heading">
                  <AudioLines size={21} aria-hidden />
                  Voice Soul
                  {voiceState === "speaking" && <span>Speaking</span>}
                  <button type="button" onClick={copyAnswer} aria-label="Copy answer">
                    {copyStatus === "Copied" ? <Check size={16} /> : <Copy size={16} />}
                    {copyStatus}
                  </button>
                </div>
                <p dir="auto">{answer}</p>
              </div>
            )}
          </section>
        )}
      </div>
    </section>
  );
}
