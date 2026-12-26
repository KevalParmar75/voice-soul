import { useEffect, useRef, useState } from "react";
import { AudioLines, Trash2 } from "lucide-react";

export type CustomCatalog = Record<
  string,
  { name: string; language: string; revoked: boolean }
>;
type Props = {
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
      <p>
        Record only your own voice in a quiet room. Sarvam transcribes your
        consent and stores the reference for synthesis. Voice Soul saves the
        voice ID and consent record. Deleting the voice removes it from Sarvam.
      </p>
      {!available ? (
        <p>Configure Sarvam to enroll a voice.</p>
      ) : !phrase ? (
        <button
          type="button"
          onClick={async () => {
            setPhrase((await challenge()) || "");
            warn("");
          }}
        >
          <AudioLines size={17} />
          Create a custom voice
        </button>
      ) : (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!clip) return;
            const form = new FormData(e.currentTarget);
            form.set("file", clip);
            await enroll(form);
            setClip(undefined);
            setPhrase("");
            warn("");
          }}
        >
          <label>
            Voice name
            <input
              required
              name="name"
              maxLength={80}
              placeholder="My support voice"
            />
          </label>
          <label>
            Recording language
            <select name="language" defaultValue="en-IN">
              {Object.entries(languages).map(([code, label]) => (
                <option key={code} value={code}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <p>
            Start with these exact words in English. Then speak naturally in
            your chosen language for the rest of the clip. This phrase expires
            in ten minutes.
          </p>
          <blockquote>{phrase}</blockquote>
          <div className="row">
            {seconds === undefined ? (
              <button disabled={waiting} type="button" onClick={record}>
                {clip ? "Record again" : "Record 14 seconds"}
              </button>
            ) : (
              <>
                <progress
                  aria-label="Recording duration"
                  max={14}
                  value={seconds}
                />
                <button
                  type="button"
                  disabled={seconds < 11}
                  onClick={() => stop.current()}
                >
                  Stop · {seconds}s
                </button>
              </>
            )}
          </div>
          <label>
            Or choose a recording with this phrase · 10–15 seconds, mono 16-bit
            PCM WAV, 16–48 kHz
            <input
              disabled={waiting || seconds !== undefined}
              type="file"
              accept=".wav,audio/wav"
              onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (f && f.size > 1500000) {
                  warn("Choose a WAV under 1.5 MB.");
                  setClip(undefined);
                } else {
                  warn("");
                  setClip(f);
                }
              }}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          {url && <audio controls src={url} />}
          <label className="check">
            <input
              key={url}
              type="checkbox"
              required
              name="consent"
              value="true"
            />
            I am the only speaker, own this recording and authorize cloning my
            voice for this workspace and its public assistants.
          </label>
          <div className="row">
            <button
              className="primary"
              disabled={!clip || waiting || seconds !== undefined}
            >
              Verify and create voice
            </button>
            <button
              type="button"
              disabled={waiting || seconds !== undefined}
              onClick={() => {
                setPhrase("");
                setClip(undefined);
              }}
            >
              Cancel
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
