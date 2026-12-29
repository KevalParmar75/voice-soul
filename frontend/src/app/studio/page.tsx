"use client";

import { LANGUAGES } from "@/components/LanguagesSection";
import { useEffect, useState, useRef, type FormEvent } from "react";
import {
  BookOpen,
  AudioLines,
  SlidersHorizontal,
  PanelsTopLeft,
  ChartColumn,
  Plus,
  LayoutDashboard,
  PanelLeft,
  Play,
  Trash2,
  RotateCw,
} from "lucide-react";
import { UploadedFiles } from "@/components/UploadedFiles";
import { AppFrame } from "@/components/AppFrame";
import { API_URL, useApp } from "@/components/AppProvider";
import { Dropdown, voiceChoice } from "@/components/Dropdown";
import "./studio.css";
import { StudioHero } from "./StudioHero";
import { CustomVoices, type CustomCatalog } from "./CustomVoices";

type Source = {
  url?: string;
  text?: string;
  depth?: number;
  limit?: number;
  id: string;
  kind: string;
  name: string;
  indexed: string;
  enabled: boolean;
  count: number;
  error?: string;
  excluded: string[];
  report?: { url: string; status: string }[];
};
type Profile = {
  name: string;
  description: string;
  speaker: string;
  pace: number;
};
type Agent = {
  name: string;
  description: string;
  avatar: string;
  welcome: string;
  greeting_language: string;
  default: string;
  languages: string[];
  personality: string;
  length: string;
  instructions: string;
  boundaries: string;
  fallback: string;
  unknown: string;
  grounding: string;
};
const defaults = {
  primary: "#3835ce",
  accent: "#5751dd",
  theme: "light",
  position: "bottom-right",
  launcher: "Label",
  width: 350,
  greeting: true,
  auto_open: false,
  microphone: true,
  autoplay: true,
  permission: "Allow microphone access to speak, or type a question.",
};
export type Site = {
  id: string;
  name: string;
  languages: string[];
  sources: Source[];
  agent?: Agent;
  voice: string;
  profile?: Profile;
  widget?: typeof defaults;
  greeting?: string;
  theme_color?: string;
  position?: string;
  audit?: { action: string; at: string }[];
  progress?: number;
};
type Dashboard = {
  custom: CustomCatalog;
  assistants: Site[];
  voices: Record<string, string>;
  available: boolean;
  usage: Record<string, number> & { limits: Record<string, number> };
};
type Result = {
  id?: string;
  answer?: string;
  audio_base64?: string;
  tts_error?: string;
  citations?: { title: string; url: string }[];
  mode?: string;
};
const tabs = ["Content", "Voice identity", "Agent", "Widget", "Usage"];
const icons = [
  BookOpen,
  AudioLines,
  SlidersHorizontal,
  PanelsTopLeft,
  ChartColumn,
];
const tips = [
  "Add a public webpage or a question and answer. This is what your assistant will use to answer visitors.",
  "Keep the default voice, choose a preset or record your own. Save any changes before continuing.",
  "Choose languages and save your settings. Then ask a question about the content you added.",
  "Check the preview, save your changes and copy the script into your website.",
  "Workspace activity since midnight UTC.",
];
const language = (code: string) =>
  new Intl.DisplayNames("en", { type: "language" }).of(
    code === "od-IN" ? "or" : code.split("-")[0],
  ) || code;
const root = "/api/studio";

function Select({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  onChange: (s: string) => void;
}) {
  const titles: Record<string, string> = {
    faq: "FAQ",
    website: "Website",
    document: "Document",
    manual: "Manual entry",
    business: "Business information",
    product: "Product information",
    policy: "Policy",
    "bottom-left": "Bottom left",
    "bottom-right": "Bottom right",
  };
  return (
    <Dropdown
      label={label}
      value={value}
      onChange={onChange}
      options={options.map((o) => ({
        value: o,
        label: o.endsWith("-IN")
          ? language(o)
          : titles[o] || o[0].toUpperCase() + o.slice(1),
      }))}
    />
  );
}

export default function Page() {
  const { user, isLoading, openAuthDialog } = useApp();
  function start(intent: string) {
    sessionStorage.setItem("studio-intent", intent);
    openAuthDialog("register");
  }
  return (
    <AppFrame>
      <main className="svw-container studio">
        {isLoading ? (
          "Loading workspace…"
        ) : user ? (
          <Workspace key={user.id} />
        ) : (
          <div className="studioGuest">
            <StudioHero
              create={() => start("create")}
              clone={() => start("clone")}
            />
          </div>
        )}
      </main>
    </AppFrame>
  );
}

function Workspace() {
  const { authFetch } = useApp();
  const [data, setData] = useState<Dashboard>();
  const [id, choose] = useState("");
  const [tab, go] = useState(-1);
  const [collapsed, collapse] = useState(false);
  const [cloneMode, setCloneMode] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ text: string; tone: "info" | "error" }>({
    text: "",
    tone: "info",
  });
  function tell(text: string, tone: "info" | "error" = "info") {
    setNotice({ text, tone });
  }
  const [progress, report] = useState<number>();
  const [result, show] = useState<Result>();
  const [sourceId, selectSource] = useState<string>();
  const [newKind, pick] = useState("website");
  const site = data?.assistants.find((s) => s.id === id);
  const sources = site?.sources.filter((s) => s.kind !== "document") ?? [];
  const source =
    sourceId === ""
      ? undefined
      : (sources.find((s) => s.id === sourceId) ?? sources[0]);
  const kind = source?.kind ?? newKind;
  const hasContent = site?.sources.some(
    (s) => s.enabled && !s.error && s.count > 0,
  );
  const path = root + "/" + id;

  async function read() {
    const res = await authFetch(root);
    if (!res.ok) throw Error("Could not load assistants. Refresh to retry.");
    return (await res.json()) as Dashboard;
  }
  useEffect(() => {
    let active = true;
    read()
      .then((d) => {
        if (active) {
          setData(d);
          const params = new URLSearchParams(location.search);
          const requested = d.assistants.find(
            (a) => a.id === params.get("assistant"),
          );
          const intent = sessionStorage.getItem("studio-intent");
          sessionStorage.removeItem("studio-intent");
          choose(
            intent === "create"
              ? ""
              : requested?.id || d.assistants[0]?.id || "",
          );
          if (intent === "clone") {
            setCloneMode(true);
            go(d.assistants.length ? 1 : 0);
          } else if (intent === "create" || requested) go(0);
        }
      })
      .catch((e) => setNotice({ text: e.message, tone: "error" }));
    return () => {
      active = false;
    };
  }, [authFetch]);

  async function send(
    url: string,
    body: object,
    method = "POST",
    message = "Saved",
  ) {
    if (busy) return;
    setBusy(true);
    tell("");
    show(undefined);
    const timer = url.includes("/sources")
      ? setInterval(
          () =>
            read()
              .then((d) =>
                report(d.assistants.find((s) => s.id === id)?.progress),
              )
              .catch(() => {}),
          1500,
        )
      : undefined;
    try {
      const res = await authFetch(url, {
        method,
        ...(body instanceof FormData
          ? { body }
          : {
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(body),
            }),
      });
      const payload = await res.json();
      if (!res.ok)
        throw Error(
          typeof payload.detail === "string"
            ? payload.detail
            : payload.detail?.[0]?.msg || "Check your settings.",
        );
      if (payload.answer || payload.audio_base64) show(payload);
      const updated = await read();
      setData(updated);
      if (url === root) {
        choose(payload.id);
        go(cloneMode ? 1 : 0);
      }
      const failedSource =
        method === "POST" && url.endsWith("/sources")
          ? (payload.sources?.at(-1) as Source | undefined)?.error
          : "";
      tell(failedSource || message, failedSource ? "error" : "info");
      return payload;
    } catch (e) {
      if (method === "DELETE")
        await read()
          .then(setData)
          .catch(() => {});
      tell(e instanceof Error ? e.message : "Please retry.", "error");
    } finally {
      clearInterval(timer);
      report(undefined);
      setBusy(false);
    }
  }
  function switchTab(i: number, cloning = false) {
    selectSource(undefined);
    pick("website");
    setCloneMode(cloning);
    window.scrollTo(0, 0);
    go(i);
    tell("");
    show(undefined);
  }
  function saveSource(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const fields = new FormData(form);
    const upload = kind === "document";
    send(
      path +
        (source ? "/sources/" + source.id : upload ? "/documents" : "/sources"),
      upload ? fields : { kind, ...Object.fromEntries(fields) },
      source ? "PUT" : "POST",
      "Index updated",
    ).then((ok) => {
      if (ok && upload) {
        form.reset();
        selectSource(undefined);
        pick("website");
      } else if (ok && !source) selectSource(ok.sources.at(-1)?.id);
    });
  }
  if (!data)
    return (
      <p role={notice.tone === "error" ? "alert" : "status"}>
        {notice.text || "Loading assistants…"}
      </p>
    );
  return (
    <>
      <aside
        className={collapsed ? "rail" : ""}
        hidden={!data.assistants.length && tab === -1}
      >
        <div className="railHead">
          <small>WORKSPACE</small>
          <button
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={() => collapse(!collapsed)}
          >
            <PanelLeft size={17} />
          </button>
        </div>
        {data.assistants.length > 0 && (
          <Dropdown
            label="Active assistant"
            isLabelHidden
            isDisabled={busy}
            value={id}
            onChange={(next) => {
              choose(next);
              switchTab(next && tab === -1 ? -1 : 0);
            }}
            options={[
              { value: "", label: "New assistant" },
              ...data.assistants.map((s) => ({ value: s.id, label: s.name })),
            ]}
          />
        )}
        <button
          aria-label="Create assistant"
          title="Create assistant"
          disabled={busy}
          onClick={() => {
            choose("");
            switchTab(0);
          }}
        >
          <Plus size={16} />
          Create assistant
        </button>
        <nav aria-label="Assistant studios">
          <button
            disabled={busy}
            aria-current={tab === -1 ? "page" : undefined}
            onClick={() => switchTab(-1)}
            title="Overview"
          >
            <LayoutDashboard size={17} />
            Overview
          </button>
          {site && (
            <>
              {tabs.map((title, i) => {
                const Icon = icons[i];
                return (
                  <button
                    key={title}
                    title={title}
                    disabled={busy}
                    aria-current={tab === i ? "page" : undefined}
                    onClick={() => switchTab(i)}
                  >
                    <Icon size={17} />
                    {title}
                  </button>
                );
              })}
            </>
          )}
        </nav>
        <div className="railLinks">
          <a href="/builder">Quick Builder</a>
          <a href="/docs">Documentation</a>
        </div>
      </aside>
      <article key={id} data-panel={tab}>
        {tab === -1 ? (
          <>
            <StudioHero
              site={site}
              voice={
                data.custom?.[site?.voice || ""]?.name ||
                site?.voice
                  ?.split("_")[0]
                  ?.replace(/^./, (c) => c.toUpperCase()) ||
                "Default voice"
              }
              create={() => {
                choose("");
                switchTab(0);
              }}
              clone={() => switchTab(site ? 1 : 0, true)}
              preview={
                site &&
                data.available &&
                (site.profile || data.voices[site.voice])
                  ? async () => {
                      const response = await authFetch(path + "/preview", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                          ...(site.profile || {
                            name: "Preview",
                            speaker: site.voice,
                          }),
                          sample:
                            LANGUAGES.find(
                              (l) =>
                                l.code ===
                                (data.voices[site.voice] ||
                                  site.agent?.default ||
                                  site.languages[0]),
                            )?.greeting || "Hello, how can I help you today?",
                        }),
                      });
                      if (!response.ok) throw Error();
                      const audio = (await response.json()).audio_base64;
                      read()
                        .then(setData)
                        .catch(() => {});
                      return audio;
                    }
                  : undefined
              }
            />
            {site ? (
              <>
                <section className="studioNext">
                  <div>
                    <strong>
                      {hasContent
                        ? "Try a question"
                        : "Give your assistant something to answer"}
                    </strong>
                    <p>
                      {hasContent
                        ? "Check an answer before adding the widget to your site."
                        : "Add a webpage or a single FAQ to " +
                          site.name +
                          " to get started."}
                    </p>
                  </div>
                  <button
                    className="primary"
                    onClick={() => switchTab(hasContent ? 2 : 0)}
                  >
                    {hasContent ? "Test assistant" : "Add content"}
                  </button>
                </section>
                <div className="studioStats">
                  <section>
                    <small>Assistants</small>
                    <strong>{data.assistants.length}</strong>
                  </section>
                  <section>
                    <small>Enabled sources</small>
                    <strong>
                      {data.assistants.reduce(
                        (n, a) =>
                          n +
                          a.sources.filter((s) => s.enabled && !s.error).length,
                        0,
                      )}
                    </strong>
                  </section>
                  <section>
                    <small>Questions today</small>
                    <strong>
                      {data.usage.turns || 0}{" "}
                      <span>/ {data.usage.limits.turns}</span>
                    </strong>
                    <progress
                      value={data.usage.turns || 0}
                      max={data.usage.limits.turns}
                    />
                  </section>
                </div>
                <h2>Your assistants</h2>
                <div className="assistantGrid">
                  {data.assistants.map((a) => (
                    <button
                      key={a.id}
                      onClick={() => {
                        choose(a.id);
                        switchTab(0);
                      }}
                    >
                      <span className="miniOrb" aria-hidden="true" />
                      <span>
                        <strong>{a.name}</strong>
                        <span>
                          {a.languages.length}{" "}
                          {a.languages.length === 1 ? "language" : "languages"}{" "}
                          · {a.sources.length}{" "}
                          {a.sources.length === 1 ? "source" : "sources"}
                        </span>
                      </span>
                    </button>
                  ))}
                </div>
              </>
            ) : (
              <div className="studioSteps">
                {tabs.slice(0, 4).map((title, i) => {
                  const Icon = icons[i];
                  return (
                    <section key={title}>
                      <Icon size={21} />
                      <strong>
                        {i + 1}.{" "}
                        {
                          [
                            "Add content",
                            "Pick a voice",
                            "Test answers",
                            "Install the widget",
                          ][i]
                        }
                      </strong>
                      <p>{tips[i]}</p>
                    </section>
                  );
                })}
              </div>
            )}
          </>
        ) : (
          <>
            <header>
              <small>{site?.name || "VOICE SOUL"}</small>
              <h1>
                {site && cloneMode
                  ? "Clone my voice"
                  : site
                    ? tabs[tab] + (tab === 4 ? " & limits" : " Studio")
                    : "Create an assistant"}
              </h1>
              <p>
                {site && cloneMode
                  ? "Record your own voice, review the clip and choose whether to use it for " +
                    site.name +
                    "."
                  : site
                    ? tips[tab]
                    : cloneMode
                      ? "First, name the assistant that will use your voice. You can record next and add website content later."
                      : "Start with a name. You can add knowledge and choose a voice next."}
              </p>
            </header>
            <div
              className={`feedback${notice.tone === "error" ? " is-error" : ""}`}
              role={notice.tone === "error" ? "alert" : "status"}
            >
              {busy
                ? progress != null
                  ? "Crawling page " + progress + "…"
                  : "Working…"
                : notice.text}
            </div>
            <fieldset disabled={busy}>
              {!site ? (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    send(
                      root,
                      Object.fromEntries(new FormData(e.currentTarget)),
                      "POST",
                      "Assistant created",
                    );
                  }}
                >
                  <label>
                    Assistant name
                    <input
                      name="name"
                      required
                      maxLength={80}
                      placeholder="North support"
                    />
                  </label>
                  <button className="primary">
                    {cloneMode
                      ? "Create assistant and continue"
                      : "Create assistant"}
                  </button>
                </form>
              ) : (
                <>
                  {!cloneMode && tab < 4 && (
                    <div
                      className="setupPath"
                      role="group"
                      aria-label="Assistant setup"
                    >
                      {[
                        "Add content",
                        "Pick a voice",
                        "Test answers",
                        "Install widget",
                      ].map((label, i) => (
                        <button
                          type="button"
                          key={label}
                          aria-current={tab === i ? "step" : undefined}
                          onClick={() => switchTab(i)}
                        >
                          <span>{i + 1}</span>
                          {label}
                        </button>
                      ))}
                    </div>
                  )}
                  {tab === 0 && (
                    <>
                      <UploadedFiles siteId={id} sources={site.sources} busy={busy} send={send} />
                      {sources.length > 0 && (
                        <Dropdown
                          label="Saved source"
                          isDisabled={busy}
                          value={source?.id ?? ""}
                          onChange={(next) => {
                            selectSource(next);
                            pick("website");
                            tell("");
                          }}
                          options={[
                            ...sources.map((s) => ({
                              value: s.id,
                              label: s.name,
                              description:
                                s.kind === "import" ? "Quick Builder" : s.kind,
                            })),
                            { value: "", label: "Add another source" },
                          ]}
                        />
                      )}
                      {source && kind === "import" ? (
                        <section>
                          <label>
                            Source name
                            <input readOnly value={source.name} />
                          </label>
                          {source.url && (
                            <label>
                              Public URL
                              <input readOnly value={source.url} />
                            </label>
                          )}
                          <p>
                            This Quick Builder index is read-only. Add another source to crawl a website with Studio settings.
                          </p>
                          <a href={`/preview/${site.id}`}>
                            View indexed content
                          </a>
                        </section>
                      ) : (
                        <form
                          key={source?.id ?? "new-" + kind}
                          onSubmit={saveSource}
                        >
                          {!source && (
                            <Select
                              label="Source type"
                              value={kind}
                              onChange={pick}
                              options={[
                                "website",
                                "document",
                                "faq",
                                "manual",
                                "business",
                                "product",
                                "policy",
                              ]}
                            />
                          )}
                          {kind === "document" ? (
                            <label>
                              PDF, DOCX, TXT, Markdown or CSV · 5 MB
                              <input
                                type="file"
                                name="file"
                                accept=".pdf,.docx,.txt,.md,.markdown,.csv"
                                required
                              />
                            </label>
                          ) : (
                            <>
                              <label>
                                {kind === "faq" ? "Question" : "Source name"}
                                <input
                                  name="name"
                                  defaultValue={source?.name}
                                  required
                                  maxLength={180}
                                />
                              </label>
                              {kind === "website" ? (
                                <>
                                  <label>
                                    Public URL
                                    <input
                                      type="url"
                                      name="url"
                                      defaultValue={source?.url}
                                      placeholder="https://example.com"
                                      required
                                    />
                                  </label>
                                  <div className="pair">
                                    <label>
                                      Link depth
                                      <input
                                        type="number"
                                        name="depth"
                                        min="0"
                                        max="4"
                                        defaultValue={source?.depth ?? 1}
                                        required
                                      />
                                    </label>
                                    <label>
                                      Page limit
                                      <input
                                        type="number"
                                        name="limit"
                                        min="1"
                                        max="25"
                                        defaultValue={source?.limit ?? 8}
                                        required
                                      />
                                    </label>
                                  </div>
                                </>
                              ) : (
                                <label>
                                  {kind === "faq" ? "Answer" : "Knowledge"}
                                  <textarea
                                    name="text"
                                    defaultValue={source?.text}
                                    required
                                    maxLength={12000}
                                  />
                                </label>
                              )}
                            </>
                          )}
                          <button className="primary">
                            {source ? "Save changes" : "Add source"}
                          </button>
                        </form>
                      )}
                      {hasContent && (
                        <div className="row">
                          <button onClick={() => switchTab(1)}>
                            Choose a voice
                          </button>
                          <button onClick={() => switchTab(2)}>
                            Test with the default voice
                          </button>
                        </div>
                      )}
                      {sources.length > 0 && <h2>Sources · {sources.length}</h2>}
                      {!site.sources.length && (
                        <p>
                          Add your first source to ground answers in your
                          content.
                        </p>
                      )}
                      {sources.map((s) => {
                        const change = (action: string, url = "") =>
                          send(
                            path + "/sources/" + s.id,
                            { action, url },
                            "POST",
                            "Index updated",
                          );
                        return (
                          <section key={s.id}>
                            <strong className="sourceName">
                              <BookOpen size={17} />
                              {s.name}
                            </strong>
                            <p>
                              {s.kind} ·{" "}
                              {s.error
                                ? "Failed"
                                : s.enabled
                                  ? "Enabled"
                                  : "Disabled"}{" "}
                              · {s.count} {s.kind === "website" || s.kind === "import"
                                ? (s.count === 1 ? "page" : "pages")
                                : (s.count === 1 ? "passage" : "passages")} ·{" "}
                              {s.indexed
                                ? new Date(s.indexed).toLocaleString()
                                : s.error
                                  ? "No index"
                                  : "Imported"}
                            </p>
                            {s.error && <p role="alert">{s.error}</p>}
                            <div className="row">
                              <button onClick={() => change("toggle")}>
                                {s.enabled ? "Disable" : "Enable"}
                              </button>
                              <button onClick={() => change("reindex")}>
                                <RotateCw size={14} />
                                Re-index
                              </button>
                              <button
                                onClick={() =>
                                  confirm(
                                    "Permanently delete " +
                                      s.name +
                                      " and its index?",
                                  ) && change("delete")
                                }
                              >
                                <Trash2 size={14} />
                                Delete
                              </button>
                            </div>
                            {s.report && (
                              <details>
                                <summary>
                                  Page report · {s.report.length}
                                </summary>
                                {s.report.map((r) => (
                                  <div key={r.url}>
                                    <p>
                                      {r.status} · {r.url}
                                    </p>
                                    {(r.status === "indexed" ||
                                      r.status === "excluded") && (
                                      <button
                                        onClick={() => change("exclude", r.url)}
                                      >
                                        {s.excluded.includes(r.url)
                                          ? "Restore"
                                          : "Exclude"}
                                      </button>
                                    )}
                                  </div>
                                ))}
                              </details>
                            )}
                          </section>
                        );
                      })}
                    </>
                  )}
                  {tab === 1 && (
                    <Voice
                      cloneMode={cloneMode}
                      changeMode={(active) => switchTab(1, active)}
                      next={() => switchTab(hasContent ? 2 : 0)}
                      hasContent={!!hasContent}
                      site={site}
                      data={data}
                      send={send}
                      save={(p) => send(path + "/profile", p, "PUT")}
                      preview={(p) =>
                        send(path + "/preview", p, "POST", "Preview ready")
                      }
                    />
                  )}
                  {tab === 2 && (
                    <AgentEditor
                      site={site}
                      langs={[...new Set(Object.values(data.voices))]}
                      save={(a) => send(path + "/agent", a, "PUT")}
                      test={(f) => send("/api/voice-ask", f, "POST", "")}
                    />
                  )}
                  {tab === 3 && (
                    <Widget
                      site={site}
                      save={(w) => send(path + "/widget", w, "PUT")}
                    />
                  )}
                  {tab === 4 && (
                    <>
                      <section>
                        {Object.entries(data.usage.limits).map(([k, v]) => (
                          <label key={k}>
                            {k} · {data.usage[k] || 0} / {v}
                            <progress max={v} value={data.usage[k] || 0} />
                          </label>
                        ))}
                      </section>
                      <section>
                        <h2>Provider activity</h2>
                        {[
                          "stt",
                          "translations",
                          "prism",
                          "llm",
                          "tokens",
                          "tts",
                          "tts_characters",
                        ].map((k) => (
                          <p key={k}>
                            {k.replace("_", " ")} · {data.usage[k] || 0}
                          </p>
                        ))}
                      </section>
                      <section>
                        <h2>Assistant history</h2>
                        {site.audit
                          ?.slice()
                          .reverse()
                          .map((a) => (
                            <p key={a.at}>
                              {a.action} · {new Date(a.at).toLocaleString()}
                            </p>
                          )) || "No changes yet."}
                      </section>
                    </>
                  )}
                  {result && (
                    <section className="studioAnswer" aria-live="polite">
                      {result.mode === "demo" && (
                        <small>Offline demo · provider unavailable</small>
                      )}
                      <strong>{result.answer}</strong>
                      {result.audio_base64 && (
                        <audio
                          autoPlay={tab === 1}
                          controls
                          src={"data:audio/wav;base64," + result.audio_base64}
                        />
                      )}
                      {result.tts_error && <p>{result.tts_error}</p>}
                      {result.citations?.map((c, i) => (
                        <p key={i}>
                          {c.title} · {c.url}
                        </p>
                      ))}
                    </section>
                  )}
                </>
              )}
            </fieldset>
          </>
        )}
      </article>
    </>
  );
}

function sameSettings<T extends object>(current: T, saved: T) {
  return (Object.keys(current) as (keyof T)[]).every(
    (key) => JSON.stringify(current[key]) === JSON.stringify(saved[key]),
  );
}

function Voice({
  cloneMode,
  changeMode,
  hasContent,
  next,
  send,
  site,
  data,
  save,
  preview,
}: {
  site: Site;
  data: Dashboard;
  cloneMode: boolean;
  changeMode: (active: boolean) => void;
  hasContent: boolean;
  next: () => void;
  send: (
    url: string,
    body: object,
    method: string,
    message: string,
  ) => Promise<
    { phrase?: string; speaker?: string; deleted?: boolean } | undefined
  >;
  save: (p: Profile) => void;
  preview: (p: Profile & { sample: string }) => void;
}) {
  const [p, set] = useState<Profile>(
    site.profile || {
      name: site.name.slice(0, 80),
      description: "",
      speaker: data.voices[site.voice]
        ? site.voice
        : Object.keys(data.voices).find((v) =>
            site.languages?.includes(data.voices[v]),
          ) || Object.keys(data.voices)[0],
      pace: 1,
    },
  );
  const [sample, type] = useState<string>();
  const initial = useRef(p);
  const custom = data.custom || {};
  const isCustom = p.speaker.startsWith("custom-");
  const previewLanguage = isCustom
    ? site.agent?.default || site.languages[0]
    : data.voices[p.speaker];
  const endpoint = root + "/voices";
  const sampleText =
    sample ?? LANGUAGES.find((l) => l.code === previewLanguage)?.greeting ?? "";
  const dirty = !sameSettings(p, site.profile || initial.current);
  return (
    <>
      {!cloneMode && (
        <button type="button" onClick={() => changeMode(true)}>
          <AudioLines size={17} />
          Clone my voice
        </button>
      )}
      {!cloneMode && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            save(p);
          }}
        >
          <small>
            SARVAM · {isCustom ? "CUSTOM VOICE" : "BULBUL V4 FLASH"} ·{" "}
            {data.available ? "Configured" : "Offline"}
          </small>
          <Dropdown
            label="Reuse a brand profile"
            placeholder={
              data.assistants.some((s) => s.profile && s.id !== site.id)
                ? "Copy from another assistant"
                : "No other profiles yet"
            }
            value=""
            onChange={(id) => {
              const profile = data.assistants.find((s) => s.id === id)?.profile;
              if (profile) set(profile);
            }}
            options={data.assistants
              .filter((s) => s.profile && s.id !== site.id)
              .map((s) => ({
                value: s.id,
                label: s.profile!.name + " · " + s.name,
              }))}
          />
          <label>
            Profile name
            <input
              required
              value={p.name}
              maxLength={80}
              onChange={(e) => set({ ...p, name: e.target.value })}
            />
          </label>
          <label>
            Description
            <input
              value={p.description}
              maxLength={300}
              onChange={(e) => set({ ...p, description: e.target.value })}
            />
          </label>
          <Dropdown
            label="Voice and language"
            value={p.speaker}
            onChange={(speaker) => set({ ...p, speaker })}
            options={[
              ...Object.entries(custom)
                .filter(([, v]) => !v.revoked)
                .map(([value, v]) => ({
                  value,
                  label: v.name,
                  description: "Custom voice",
                  icon: <AudioLines size={17} aria-hidden />,
                })),
              ...Object.entries(data.voices).map(([id, lang]) =>
                voiceChoice(id, language(lang)),
              ),
            ]}
          />
          <p>
            {isCustom
              ? "This voice speaks all enabled languages. Save the profile to apply it."
              : "Other languages use their own matched voices. Set the conversation language in Agent Studio."}
          </p>
          <label>
            Speed · {p.pace.toFixed(2)}×
            <input
              type="range"
              min=".8"
              max="1.4"
              step=".05"
              value={p.pace}
              onChange={(e) => set({ ...p, pace: Number(e.target.value) })}
            />
          </label>
          <label>
            Sample in {language(previewLanguage)}
            <textarea
              value={sampleText}
              maxLength={450}
              onChange={(e) => type(e.target.value)}
            />
          </label>
          <div className={dirty ? "row saveStrip" : "row"}>
            {dirty && <span>Unsaved changes</span>}
            <button
              type="button"
              disabled={!data.available || !sampleText.trim() || !p.name.trim()}
              onClick={() => preview({ ...p, sample: sampleText })}
            >
              <Play size={15} />
              Preview
            </button>
            <button className="primary">Save profile</button>
          </div>
        </form>
      )}
      <CustomVoices
        key={cloneMode ? "enroll" : "catalog"}
        active={cloneMode}
        cancel={() => changeMode(false)}
        assistant={site.name}
        applied={site.voice}
        preview={() => preview({ ...p, sample: sampleText })}
        apply={() => save(p)}
        next={next}
        hasContent={hasContent}
        catalog={custom}
        available={data.available}
        languages={Object.fromEntries(
          Object.values(data.voices).map((l) => [l, language(l)]),
        )}
        challenge={async () =>
          (await send(endpoint + "/challenge", {}, "POST", ""))?.phrase
        }
        enroll={async (form) => {
          const result = await send(endpoint, form, "POST", "Voice created.");
          if (result?.speaker) {
            type(undefined);
            set({
              ...p,
              name: (p.name.trim() || site.name).slice(0, 80),
              speaker: result.speaker,
            });
          }
          return result?.speaker;
        }}
        remove={async (id) => {
          await send(endpoint + "/" + id, {}, "DELETE", "Voice deleted");
          if (id === p.speaker)
            set({
              ...p,
              speaker:
                Object.keys(data.voices).find(
                  (v) => data.voices[v] === site.languages[0],
                ) || "ishita_en_customer",
            });
        }}
      />
    </>
  );
}

function AgentEditor({
  site,
  langs,
  save,
  test,
}: {
  site: Site;
  langs: string[];
  save: (a: Agent) => void;
  test: (f: FormData) => void;
}) {
  const choices = site.languages?.length ? site.languages : langs;
  const [a, set] = useState<Agent>(
    site.agent || {
      name: site.name,
      description: "",
      avatar: "",
      welcome: site.greeting || "",
      default: choices[0],
      languages: choices,
      greeting_language: choices[0],
      personality: "Friendly",
      length: "Standard",
      instructions: "",
      boundaries: "",
      fallback: "",
      grounding: "Standard",
      unknown: "Contact",
    },
  );
  const initial = useRef(a);
  const field = (key: keyof Agent, label: string, limit: number) => (
    <label>
      {label}
      <input
        type={key === "avatar" ? "url" : "text"}
        required={key === "name"}
        maxLength={limit}
        value={a[key]}
        onChange={(e) => set({ ...a, [key]: e.target.value })}
      />
    </label>
  );
  const select = (key: keyof Agent, label: string, options: string[]) => (
    <Select
      label={label}
      options={options}
      value={String(a[key])}
      onChange={(v) => set({ ...a, [key]: v })}
    />
  );
  return (
    <>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          save(a);
        }}
      >
        <h2>Identity</h2>
        {field("name", "Assistant name", 80)}
        {field("description", "Description", 300)}
        {field("avatar", "Avatar URL · HTTPS", 500)}
        {field("welcome", "Welcome message", 350)}
        <h2>Languages</h2>
        <div className="row">
          {langs.map((l) => (
            <label className="check" key={l}>
              <input
                type="checkbox"
                checked={a.languages.includes(l)}
                onChange={(e) => {
                  const languages = e.target.checked
                    ? [...a.languages, l]
                    : a.languages.filter((v) => v !== l);
                  if (languages.length)
                    set({
                      ...a,
                      languages,
                      default: languages.includes(a.default)
                        ? a.default
                        : languages[0],
                      greeting_language: languages.includes(a.greeting_language)
                        ? a.greeting_language
                        : languages[0],
                    });
                }}
              />
              {language(l)}
            </label>
          ))}
        </div>
        <div className="pair">
          {select("default", "Default", a.languages)}
          {select("greeting_language", "Greeting", a.languages)}
        </div>
        <h2>Conversation</h2>
        <div className="pair">
          {select("personality", "Personality", [
            "Friendly",
            "Professional",
            "Conversational",
            "Formal",
            "Concise",
            "Custom",
          ])}
          {select("length", "Length", ["Brief", "Standard", "Detailed"])}
        </div>
        <label>
          Additional instructions
          <textarea
            maxLength={1000}
            value={a.instructions}
            onChange={(e) => set({ ...a, instructions: e.target.value })}
          />
        </label>
        {field("boundaries", "Topic boundaries", 500)}
        <div className="pair">
          {select("grounding", "Grounding", ["Standard", "Strict"])}
          {select("unknown", "Unknown answers", ["Contact", "Abstain"])}
        </div>
        <p>
          Strict uses matched evidence only. Contact offers available support
          details.
        </p>
        {field(
          "fallback",
          "Fallback message · blank for localized default",
          350,
        )}
        <div className="row editorActions">
          {!sameSettings(a, site.agent || initial.current) && (
            <span>Unsaved changes</span>
          )}
          <button className="primary">Save agent</button>
        </div>
      </form>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          test(new FormData(e.currentTarget));
        }}
      >
        <h2>Test saved assistant</h2>
        <input type="hidden" name="site_id" value={site.id} />
        <Dropdown
          key={site.agent?.default}
          label="Language"
          name="language_code"
          defaultValue={site.agent?.default}
          options={choices.map((value) => ({ value, label: language(value) }))}
        />
        <label>
          Question
          <input name="text_query" required maxLength={1000} />
        </label>
        <button>Ask assistant</button>
      </form>
    </>
  );
}

function Widget({
  site,
  save,
}: {
  site: Site;
  save: (w: typeof defaults) => void;
}) {
  const [w, set] = useState(
    site.widget || {
      ...defaults,
      primary: site.theme_color || defaults.primary,
      position: site.position || defaults.position,
    },
  );
  const initial = useRef(w);
  const [copied, copy] = useState("");
  const attrs =
    ' data-site-id="' + site.id + '" data-api-url="' + API_URL + '"';
  const snippet =
    '<script async src="' +
    window.location.origin +
    '/widget.js" data-studio' +
    attrs +
    "></script>";
  const config = {
    ...w,
    name: site.name,
    avatar: site.agent?.avatar,
    welcome: site.agent?.welcome || site.greeting,
    languages: site.languages,
    default: site.agent?.default,
    greeting_language: site.agent?.greeting_language,
    auto_open: true,
  };
  const preview =
    '<body><script src="/widget.js"' +
    attrs +
    ' data-preview="' +
    encodeURIComponent(JSON.stringify(config)) +
    '"></script>';
  return (
    <>
      <div className="widgetGrid">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            save(w);
          }}
        >
          <div className="pair">
            {(["primary", "accent"] as const).map((k) => (
              <label key={k}>
                {k}
                <input
                  type="color"
                  value={w[k]}
                  onChange={(e) => set({ ...w, [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
          <Select
            label="Theme"
            options={["light", "dark", "system"]}
            value={w.theme}
            onChange={(theme) => set({ ...w, theme })}
          />
          <Select
            label="Position"
            options={["bottom-left", "bottom-right"]}
            value={w.position}
            onChange={(position) => set({ ...w, position })}
          />
          <Select
            label="Launcher"
            options={["Label", "Compact"]}
            value={w.launcher}
            onChange={(launcher) => set({ ...w, launcher })}
          />
          <label>
            Width · {w.width}px
            <input
              type="range"
              min="280"
              max="460"
              value={w.width}
              onChange={(e) => set({ ...w, width: Number(e.target.value) })}
            />
          </label>
          {(["greeting", "auto_open", "microphone", "autoplay"] as const).map(
            (k) => (
              <label key={k} className="check">
                <input
                  type="checkbox"
                  checked={w[k]}
                  onChange={(e) => set({ ...w, [k]: e.target.checked })}
                />
                {k.replace("_", " ")}
              </label>
            ),
          )}
          <label>
            Microphone message
            <input
              maxLength={140}
              value={w.permission}
              onChange={(e) => set({ ...w, permission: e.target.value })}
            />
          </label>
          <div className="row editorActions">
            {!sameSettings(w, site.widget || initial.current) && (
              <span>Unsaved changes</span>
            )}
            <button className="primary">Save widget</button>
          </div>
        </form>
        <div>
          <iframe title="Live widget preview" srcDoc={preview} />
          <p>
            Preview opens automatically. Edit the name, avatar, greeting and
            default language in Agent Studio.
          </p>
        </div>
      </div>
      <section>
        <h2>Deploy</h2>
        <p>
          Save changes, then paste before the closing body tag. Allow your
          website origin on the API server.
        </p>
        <code>{snippet}</code>
        <button
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(snippet);
              copy("Copied");
            } catch {
              copy("Select the code above to copy manually");
            }
          }}
        >
          {copied || "Copy embed"}
        </button>
      </section>
    </>
  );
}
