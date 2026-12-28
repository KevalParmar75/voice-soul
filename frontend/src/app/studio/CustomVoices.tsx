import { LANGUAGES } from "@/components/LanguagesSection";
import { Dropdown } from "@/components/Dropdown";
import { useEffect, useRef, useState } from "react";
import { AudioLines, Trash2 } from "lucide-react";

export type CustomCatalog = Record<
  string,
  { name: string; language: string; revoked: boolean }
>;
type Props = {
  active: boolean;
  cancel: () => void;
  assistant: string;
  applied: string;
  preview: () => void;
  apply: () => void;
  next: () => void;
  hasContent: boolean;
  catalog: CustomCatalog;
  available: boolean;
  languages: Record<string, string>;
  enroll: (form: FormData) => Promise<string | undefined>;
  remove: (id: string) => Promise<void>;
  challenge: () => Promise<string | undefined>;
};

// Normalize browser recordings to a mono PCM WAV without uploading the original.
async function toWav(blob: Blob) {
  const rate = 24000;
  const context = new OfflineAudioContext(1, rate, rate);
  const decoded = await context.decodeAudioData(await blob.arrayBuffer());
  const n = Math.min(decoded.length, rate * 15);
  if (n < rate * 10) throw Error("Record at least ten seconds.");
  const buffer = new ArrayBuffer(44 + 2 * n);
  const view = new DataView(buffer);
  function label(at: number, value: string) {
    for (let i = 0; i < value.length; i++)
      view.setUint8(at + i, value.charCodeAt(i));
  }
  label(0, "RIFF");
  view.setUint32(4, 36 + 2 * n, true);
  label(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  label(36, "data");
  view.setUint32(40, n * 2, true);
  const pcm = decoded.getChannelData(0);
  for (let i = 0; i < n; i++)
    view.setInt16(44 + 2 * i, Math.max(-1, Math.min(1, pcm[i])) * 32767, true);
  return new File([buffer], "reference.wav", { type: "audio/wav" });
}

export function CustomVoices({
  active,
  cancel,
  assistant,
  applied,
  preview,
  apply,
  next,
  hasContent,
  catalog,
  available,
  languages,
  enroll,
  remove,
  challenge,
}: Props) {
  const [phrase, setPhrase] = useState("");
  const [clip, setClip] = useState<File>();
  const [url, setUrl] = useState("");
  const [seconds, tick] = useState<number>();
  const [error, warn] = useState("");
  const [waiting, wait] = useState(false);
  const stop = useRef<() => void>(() => {});
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      stop.current();
    };
  }, []);
  useEffect(() => {
    if (!clip) {
      setUrl("");
      return;
    }
    const src = URL.createObjectURL(clip);
    setUrl(src);
    return () => URL.revokeObjectURL(src);
  }, [clip]);

  async function record() {
    warn("");
    setClip(undefined);
    wait(true);
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1 },
      });
      const mic = stream;
      if (!mounted.current) {
        mic.getTracks().forEach((t) => t.stop());
        return;
      }
      const recorder = new MediaRecorder(mic);
      const parts: Blob[] = [];
      recorder.ondataavailable = (e) => parts.push(e.data);
      let elapsed = 0;
      recorder.start();
      tick(0);
      const timer = setInterval(() => {
        tick(++elapsed);
        if (elapsed >= 14) stop.current();
      }, 1000);
      stop.current = () => {
        clearInterval(timer);
        if (recorder.state !== "inactive") recorder.stop();
        mic.getTracks().forEach((t) => t.stop());
      };
      recorder.onstop = async () => {
        stop.current();
        if (!mounted.current) return;
        tick(undefined);
        wait(true);
        try {
          setClip(await toWav(new Blob(parts, { type: recorder.mimeType })));
        } catch {
          warn("Could not read the recording. Try again or choose a WAV file.");
        } finally {
          wait(false);
        }
      };
    } catch {
      stream?.getTracks().forEach((t) => t.stop());
      warn("Allow microphone access over HTTPS or choose a WAV file.");
    } finally {
      wait(false);
    }
  }

  const [name, setName] = useState("");
  const [language, setLanguage] = useState("en-IN");
  const [created, setCreated] = useState("");
  const [expires, setExpires] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [consent, setConsent] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const step = created ? 4 : clip ? 3 : phrase ? 2 : 1;
  useEffect(() => {
    if (active) heading.current?.focus();
  }, [step, active]);
  useEffect(() => {
    if (!expires || created) return;
    const timer = setInterval(() => {
      const left = Math.max(0, Math.ceil((expires - Date.now()) / 1000));
      setRemaining(left);
      if (!left) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [expires, created]);

  function resetClip() {
    setClip(undefined);
    setConsent(false);
    warn("");
  }
  async function getPhrase() {
    const words = await challenge();
    if (!words) return;
    resetClip();
    setPhrase(words);
    setRemaining(600);
    setExpires(Date.now() + 600000);
  }
  const recording = seconds !== undefined;
  const appliedHere = created && created === applied;
  const example = LANGUAGES.find((item) => item.code === language)?.greeting;
  if (active)
    return (
      <section className="customVoices cloneGuide">
        <div>
          {available && <small>STEP {step} OF 4</small>}
          <h2 ref={heading} tabIndex={-1}>
            {
              [
                "Name your voice",
                "Read both parts in one take",
                "Check your recording",
                appliedHere ? "Your voice is active" : "Your voice is ready",
              ][step - 1]
            }
          </h2>
        </div>
        {!available ? (
          <p>
            Voice cloning is unavailable. Ask the site operator to connect
            Sarvam, or choose a preset voice.
          </p>
        ) : created ? (
          <>
            <p role="status">
              {appliedHere
                ? assistant + " now uses " + name + "."
                : name +
                  " is saved in your workspace. Preview it, then apply it to " +
                  assistant +
                  " so visitors hear it."}
            </p>
            {appliedHere && (
              <p>
                {hasContent
                  ? "Ask a question to hear your assistant reply."
                  : "Add a website or FAQ so your assistant knows what to say."}
              </p>
            )}
            <div className="row">
              <button onClick={preview}>Preview voice</button>
              {appliedHere ? (
                <button className="primary" onClick={next}>
                  {hasContent ? "Test assistant" : "Add content"}
                </button>
              ) : (
                <button className="primary" onClick={apply}>
                  Use voice for {assistant}
                </button>
              )}
            </div>
          </>
        ) : !phrase ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void getPhrase();
            }}
          >
            <p>
              Find a quiet place and use only your own voice. You’ll read a
              short English consent phrase, then speak in your chosen language.
              The recording stops after 14 seconds.
            </p>
            <label>
              Voice name
              <input
                required
                maxLength={80}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="My support voice"
              />
            </label>
            <Dropdown
              label="Recording language"
              value={language}
              onChange={setLanguage}
              options={Object.entries(languages).map(([value, label]) => ({
                value,
                label,
              }))}
            />
            <p>
              This is the language you’ll speak after the English phrase. Your
              assistant can still answer in other enabled languages.
            </p>
            <button disabled={!name.trim()} className="primary">
              Show my reading script
            </button>
          </form>
        ) : !remaining && !recording ? (
          <>
            <p role="alert">
              Your phrase expired. Get a new one and record again. Your voice
              name and language are saved for this attempt.
            </p>
            <button className="primary" onClick={getPhrase}>
              Get a new phrase
            </button>
          </>
        ) : !clip ? (
          <>
            <p>
              Start recording, allow microphone access and wait for the timer.
              Begin with the first word shown below.
            </p>
            <div className="readScript">
              <strong>
                1. Read exactly in English, including the last four words
              </strong>
              <blockquote lang="en">{phrase}</blockquote>
              <strong>
                2. Keep speaking in {languages[language]} until the timer ends
              </strong>
              <p>
                Try this greeting, then describe your website in your own words.
              </p>
              <blockquote lang={language}>{example}</blockquote>
            </div>
            {recording ? (
              <>
                <strong role="status">Recording · {14 - seconds}s left</strong>
                <progress
                  aria-label="Recording duration"
                  max={14}
                  value={seconds}
                />
                <button disabled={seconds < 11} onClick={() => stop.current()}>
                  Stop recording
                </button>
              </>
            ) : (
              <>
                <div className="row">
                  <button
                    className="primary"
                    disabled={waiting}
                    onClick={record}
                  >
                    <AudioLines size={17} />
                    {waiting
                      ? "Preparing microphone or audio…"
                      : "Start recording"}
                  </button>
                  <span>
                    Phrase valid for {Math.floor(remaining / 60)}:
                    {String(remaining % 60).padStart(2, "0")}
                  </span>
                </div>
                <details>
                  <summary>Upload a WAV file instead</summary>
                  <label>
                    Include both parts above in one 10–15 second recording. Use
                    mono 16-bit PCM WAV, 16–48 kHz, up to 1.5 MB.
                    <input
                      disabled={waiting}
                      type="file"
                      accept=".wav,audio/wav"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (!f) return;
                        if (f.size > 1500000) {
                          warn("Choose a WAV under 1.5 MB.");
                          e.target.value = "";
                          return;
                        }
                        resetClip();
                        setClip(f);
                      }}
                    />
                  </label>
                </details>
                <button
                  disabled={waiting}
                  onClick={() => {
                    setPhrase("");
                    setExpires(0);
                    warn("");
                  }}
                >
                  Edit name or language
                </button>
              </>
            )}
          </>
        ) : (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (!consent) return;
              const form = new FormData();
              form.set("file", clip);
              form.set("name", name.trim());
              form.set("language", language);
              form.set("consent", "true");
              const key = await enroll(form);
              resetClip();
              setExpires(0);
              setPhrase("");
              if (key) setCreated(key);
              else
                warn(
                  "Check the error above. When ready, request a new script and record again.",
                );
            }}
          >
            <p>
              Listen for a clear voice and check that the very first words match
              this phrase.
            </p>
            <blockquote lang="en">{phrase}</blockquote>
            {url && <audio aria-label="Your recording" controls src={url} />}
            <button type="button" onClick={resetClip}>
              Record again
            </button>
            <p>
              Sarvam checks the phrase and stores a voice reference. Voice Soul
              keeps the voice ID and consent record. You can delete the voice
              under Your voices.
            </p>
            <label className="check">
              <input
                type="checkbox"
                required
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
              />
              I am the only speaker, own this recording and authorize cloning my
              voice for this workspace and its public assistants.
            </label>
            <button className="primary" disabled={!consent}>
              Verify and create voice
            </button>
          </form>
        )}
        {error && <p role="alert">{error}</p>}
        <button disabled={waiting || recording} onClick={cancel}>
          {created || !available ? "Back to voice settings" : "Cancel"}
        </button>
      </section>
    );
  if (!Object.keys(catalog).length) return null;

  return (
    <section className="customVoices">
      <small>SARVAM · INSTANT VOICE CLONING</small>
      <h2>Your voices</h2>
      {Object.entries(catalog).map(([id, item]) => (
        <div className="voiceItem" key={id}>
          <div>
            <strong>{item.name}</strong>
            <p>
              {item.revoked
                ? "Disabled · deletion pending"
                : languages[item.language] + " · Workspace voice"}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              if (
                confirm(
                  "Delete " +
                    item.name +
                    " from Sarvam? Every assistant using it will switch to a preset.",
                )
              )
                void remove(id);
            }}
          >
            <Trash2 size={15} />
            {item.revoked ? "Retry deletion" : "Delete"}
          </button>
        </div>
      ))}
    </section>
  );
}
