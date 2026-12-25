"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Mic, Square, Volume2 } from "lucide-react";
import { API_URL } from "./AppProvider";

export type VoiceState = "idle" | "listening" | "processing" | "speaking";

export function LandingHero({
  waveformSlot,
  onVoiceStateChange,
  onAudioLevelChange,
}: {
  waveformSlot?: React.ReactNode;
  onVoiceStateChange?: (state: VoiceState) => void;
  onAudioLevelChange?: (level: number) => void;
}) {
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [statusText, setStatusText] = useState<string>(
    "Tap the mic to ask our demo site anything."
  );
  const [errorText, setErrorText] = useState<string>("");
  const [transcript, setTranscript] = useState<string>("");
  const [answer, setAnswer] = useState<string>("");

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);

  const updateState = useCallback(
    (next: VoiceState) => {
      setVoiceState(next);
      onVoiceStateChange?.(next);
    },
    [onVoiceStateChange]
  );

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
    stopMeter();
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, [stopMeter]);

  useEffect(() => {
    return () => {
      stopMedia();
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
    };
  }, [stopMedia]);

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

  async function sendAudio(blob: Blob) {
    updateState("processing");
    setStatusText("Listening understood — thinking...");
    setErrorText("");

    try {
      const fd = new FormData();
      fd.append("site_id", "demo-payflow");
      fd.append("language_code", "unknown");
      fd.append("audio", blob, "hero-voice.webm");

      const res = await fetch(`${API_URL}/api/voice-ask`, {
        method: "POST",
        body: fd,
      });

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Server returned ${res.status}`);
      }

      const data = await res.json();
      setTranscript(data.transcript || "");
      setAnswer(data.answer || "");

      if (data.audio_base64) {
        const audio = new Audio(`data:audio/wav;base64,${data.audio_base64}`);
        audioRef.current = audio;
        updateState("speaking");
        setStatusText("Speaking reply...");
        startPlaybackMeter(audio);
        audio.onended = () => {
          stopMeter();
          updateState("idle");
          setStatusText("Tap the mic to ask another question.");
        };
        audio.onerror = () => {
          stopMeter();
          updateState("idle");
          setStatusText("Reply ready above (audio playback unavailable).");
        };
        await audio.play().catch(() => {
          stopMeter();
          updateState("idle");
          setStatusText("Reply ready above (browser blocked audio playback).");
        });
      } else {
        updateState("idle");
        setStatusText("Reply ready above.");
      }
    } catch (err) {
      stopMeter();
      updateState("idle");
      setStatusText("");
      setErrorText(
        err instanceof Error
          ? `Could not reach the voice demo: ${err.message}`
          : "Could not reach the voice demo. Please try again."
      );
    }
  }

  async function handleMicClick() {
    setErrorText("");

    if (voiceState === "speaking") {
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
      stopMeter();
      updateState("idle");
      setStatusText("Tap the mic to ask another question.");
      return;
    }

    if (voiceState === "listening") {
      recorderRef.current?.stop();
      stopMedia();
      return;
    }

    if (voiceState === "processing") return;

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia
    ) {
      setErrorText(
        "Microphone access isn't supported in this browser. Try the Live Demo page to type instead."
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        stopMedia();
        if (blob.size < 200) {
          updateState("idle");
          setErrorText("No audio captured. Please tap the mic and speak clearly.");
          return;
        }
        sendAudio(blob);
      };

      recorder.start();
      updateState("listening");
      setStatusText("Listening... tap again to send.");
      startMicMeter(stream);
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
      : "Start voice demo";

  return (
    <section className="svw-hero" aria-label="Voice demo hero">
      {waveformSlot}
      <div className="svw-container svw-hero-inner">
        <h1 className="svw-hero-title">Let your website speak for itself.</h1>

        <p className="svw-hero-sub">
          A multilingual voice widget for any site. Visitors speak naturally in
          their language and hear grounded answers back.
        </p>

        <div className="svw-hero-mic-wrap">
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

          <p className="svw-hero-status" role="status" aria-live="polite">
            {errorText ? (
              <span className="svw-hero-error">{errorText}</span>
            ) : (
              statusText
            )}
          </p>
        </div>

        <Link href="/builder" className="svw-hero-cta">
          Create a widget
        </Link>

        {(transcript || answer) && (
          <div className="svw-hero-reply" aria-live="polite">
            {transcript && (
              <p className="svw-hero-reply-line">
                <span className="svw-hero-reply-label">You</span>
                <span>{transcript}</span>
              </p>
            )}
            {answer && (
              <p className="svw-hero-reply-line">
                <span
                  className={`svw-hero-reply-label ${
                    voiceState === "speaking" ? "is-speaking" : ""
                  }`}
                >
                  Answer
                </span>
                <span>{answer}</span>
              </p>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
