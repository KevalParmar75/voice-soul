(async function () {
  if (window.__SARVAM_VOICE_WIDGET_LOADED__) return;
  window.__SARVAM_VOICE_WIDGET_LOADED__ = true;

  const scripts = document.querySelectorAll('script[src*="widget.js"]');
  const script = document.currentScript || scripts[scripts.length - 1];

  const MAX_RECORDING_MS = 30000;
  const MAX_HISTORY_TURNS = 6;
  const MIME_CANDIDATES = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
  ];

  function sanitizeColor(value) {
    const fallback = "#ea580c";
    if (!value) return fallback;
    const trimmed = String(value).trim();
    if (/^#[0-9a-fA-F]{3,8}$/.test(trimmed)) return trimmed;
    if (/^(rgb|hsl)a?\(\s*[\d.,%\s/]+\)$/.test(trimmed)) return trimmed;
    return fallback;
  }

  function safeExternalUrl(value) {
    if (!value) return null;
    try {
      const parsed = new URL(String(value), window.location.origin);
      if (parsed.protocol === "http:" || parsed.protocol === "https:") {
        return parsed.href;
      }
    } catch (_) {
      return null;
    }
    return null;
  }

  function pickRecorderMimeType() {
    if (
      typeof MediaRecorder === "undefined" ||
      typeof MediaRecorder.isTypeSupported !== "function"
    ) {
      return undefined;
    }
    for (let i = 0; i < MIME_CANDIDATES.length; i++) {
      if (MediaRecorder.isTypeSupported(MIME_CANDIDATES[i])) {
        return MIME_CANDIDATES[i];
      }
    }
    return undefined;
  }

  function audioExtensionForMime(mimeType) {
    return mimeType && mimeType.toLowerCase().includes("mp4") ? "mp4" : "webm";
  }

  const siteId = script?.getAttribute("data-site-id") || "demo-payflow";
  const apiUrl = (
    script?.getAttribute("data-api-url") || "http://localhost:8000"
  ).replace(/\/+$/, "");
  let config = {};
  if (script?.dataset.preview) {
    config = JSON.parse(decodeURIComponent(script.dataset.preview));
  } else if (script?.hasAttribute("data-studio")) {
    try {
      const res = await fetch(apiUrl + "/api/widget/" + encodeURIComponent(siteId), {cache:"no-store"});
      if (!res.ok) throw new Error();
      config = await res.json();
    } catch {
      console.warn("Voice Soul could not load the assistant.");
      window.__SARVAM_VOICE_WIDGET_LOADED__ = false;
      return;
    }
  }
  const themeColor = sanitizeColor(config.primary || script?.getAttribute("data-theme-color"));
  const position = config.position || script?.getAttribute("data-position") || "bottom-right";
  const langs = config.languages || (script?.getAttribute("data-langs") || "en-IN,hi-IN,ta-IN,te-IN")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const greeting = config.welcome ||
    script?.getAttribute("data-greeting") ||
    "Namaste! Ask me anything in your language.";

  const LANG_LABELS = {
    "en-IN": "English",
    "hi-IN": "हिन्दी",
    "ta-IN": "தமிழ்",
    "te-IN": "తెలుగు",
    "kn-IN": "ಕನ್ನಡ",
    "bn-IN": "বাংলা",
    "ml-IN": "മലയാളം",
    "mr-IN": "मराठी",
    "gu-IN": "ગુજરાતી",
    "pa-IN": "ਪੰਜਾਬੀ",
    "od-IN": "ଓଡ଼ିଆ",
  };

  const host = document.createElement("div");
  host.id = "sarvam-voice-widget-host";
  document.body.appendChild(host);
  const shadow = host.attachShadow({ mode: "open" });

  const isLeft = position === "bottom-left";
  const micIcon = '<rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3"/>';
  const icon = (paths) => `<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`;
  shadow.innerHTML = `
    <style>
      :host { all: initial; font-family: "Plus Jakarta Sans", system-ui, -apple-system, sans-serif; }
      .svw-root { position: fixed; bottom: 24px; ${isLeft ? "left: 24px;" : "right: 24px;"} z-index: 2147483647; display: flex; flex-direction: column; align-items: ${isLeft ? "flex-start" : "flex-end"}; gap: 12px; }
      .svw-panel { max-height:calc(100dvh - 112px); width: 340px; max-width: calc(100vw - 32px); background: #0f1115; color: #f4f4f5; border: 1px solid #27272a; border-radius: 18px; box-shadow: 0 20px 50px rgba(0,0,0,0.45); overflow: hidden; display: none; flex-direction: column; }
      .svw-panel.open { display: flex; animation: svw-pop 0.18s ease-out; }
      @keyframes svw-pop { from { opacity: 0; transform: translateY(8px) scale(0.97); } to { opacity: 1; transform: translateY(0) scale(1); } }
      .svw-head { padding: 14px 16px; background: #16181d; border-bottom: 1px solid #27272a; display: flex; align-items: center; justify-content: space-between; }
      .svw-brand { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14px; }
      .svw-dot { width: 8px; height: 8px; border-radius: 999px; background: ${themeColor}; box-shadow: 0 0 10px ${themeColor}; transition: background-color 0.2s, box-shadow 0.2s; }
      .svw-panel[data-state="speaking"] .svw-dot { background: #4fd1c5; box-shadow: 0 0 10px #4fd1c5; }
      .svw-panel[data-state="recording"] .svw-dot { background: #ef4444; box-shadow: 0 0 10px #ef4444; }
      .svw-panel[data-state="error"] .svw-dot { background: #f59e0b; box-shadow: 0 0 10px #f59e0b; }
      .svw-close { background: none; border: none; color: #a1a1aa; cursor: pointer; font-size: 18px; line-height: 1; padding: 2px 6px; border-radius: 6px; }
      .svw-close:hover { background: #27272a; color: #fff; }
      .svw-langs { display: flex; flex-wrap: wrap; gap: 6px; padding: 10px 16px; border-bottom: 1px solid #1f2229; }
      .svw-lang { font-size: 11px; padding: 4px 10px; border-radius: 999px; border: 1px solid #27272a; background: #181a20; color: #d4d4d8; cursor: pointer; }
      .svw-lang.active { border-color: ${themeColor}; background: ${themeColor}22; color: #fff; font-weight: 600; }
      .svw-body { padding: 16px; display: flex; flex-direction: column; gap: 10px; max-height: 280px; overflow-y: auto; font-size: 13px; line-height: 1.5; }
      .svw-msg { padding: 10px 12px; border-radius: 12px; background: #181a20; border: 1px solid #27272a; white-space: pre-wrap; word-break: break-word; }
      .svw-msg.user { background: ${themeColor}22; border-color: ${themeColor}55; align-self: flex-end; max-width: 90%; }
      .svw-msg.bot { align-self: flex-start; max-width: 95%; }
      .svw-cites { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
      .svw-cite { font-size: 10px; padding: 2px 7px; border-radius: 6px; background: #27272a; color: #d4d4d8; text-decoration: none; }
      .svw-cite:hover { color: #fff; background: #3f3f46; }
      .svw-foot { padding: 12px 14px; border-top: 1px solid #27272a; display: flex; align-items: center; gap: 8px; background: #16181d; }
      .svw-input { min-width:0; flex: 1; background: #0f1115; border: 1px solid #27272a; color: #f4f4f5; border-radius: 10px; padding: 8px 10px; font-size: 13px; outline: none; }
      .svw-input:focus { border-color: ${themeColor}; }
      .svw-mic { width: 38px; height: 38px; border-radius: 999px; border: none; background: ${themeColor}; color: #fff; cursor: pointer; display: flex; align-items: center; justify-content: center; flex-shrink: 0; font-size: 16px; transition: transform 0.12s, background-color 0.2s, opacity 0.2s; }
      .svw-mic:hover:not(:disabled) { transform: scale(1.05); }
      .svw-mic:disabled { opacity: 0.6; cursor: wait; }
      .svw-mic.recording { background: #ef4444; animation: svw-pulse 1s infinite; }
      .svw-mic.processing { background: #3f3f46; }
      .svw-mic.speaking { background: #0f766e; }
      @keyframes svw-pulse { 0%,100% { box-shadow: 0 0 0 0 rgba(239,68,68,0.6); } 50% { box-shadow: 0 0 0 10px rgba(239,68,68,0); } }
      .svw-fab { height: 54px; padding: 0 20px; border-radius: 999px; border: none; background: ${themeColor}; color: #fff; font-weight: 600; font-size: 14px; cursor: pointer;  display: flex; align-items: center; gap: 8px; transition: transform 0.15s; }
      .svw-mic, .svw-fab {
        background-image: linear-gradient(#ffffff20, transparent 55%, #00000010);
        box-shadow: inset 0 1px 1px #ffffff55, inset 0 -1px 1px #0002, 0 2px 4px #0002, 0 7px 18px #0002;
      }
      .svw-lang, .svw-msg { box-shadow: inset 0 1px #ffffff0d, 0 2px 4px #0002; }
      .svw-input { box-shadow: inset 0 2px 4px #0003; }
      .svw-fab:hover { transform: translateY(-1px); }
      @media (max-width: 420px) {
        .svw-root { bottom: 16px; ${isLeft ? "left" : "right"}: 16px; }
        .svw-panel { box-sizing: border-box; }
      }
      .svw-fab:active, .svw-mic:active:not(:disabled) { transform: scale(.98); }
      @media (prefers-reduced-motion: reduce) {
        .svw-root * { animation: none !important; transition: none !important; transform: none !important; }
      }
      .svw-status { font-size: 11px; color: #a1a1aa; padding: 0 16px 8px; min-height: 16px; }
      .svw-status.error { color: #fbbf24; }
    </style>
    <div class="svw-root">
      <div class="svw-panel" id="svw-panel" data-state="idle">
        <div class="svw-head">
          <div class="svw-brand"><span class="svw-dot"></span> Voice Soul</div>
          <button class="svw-close" id="svw-close" aria-label="Close">×</button>
        </div>
        <div class="svw-langs" id="svw-langs"></div>
        <div class="svw-body" id="svw-body">
          <div class="svw-msg bot" id="svw-greeting"></div>
        </div>
        <div class="svw-status" id="svw-status" role="status" aria-live="polite">Ready · Click mic or type</div>
        <div class="svw-foot">
          <input class="svw-input" id="svw-input" type="text" placeholder="Ask a question..." />
          <button class="svw-mic" id="svw-mic" title="Click to speak" aria-label="Start voice recording">${icon(micIcon)}</button>
        </div>
      </div>
      <button class="svw-fab" id="svw-fab">
        ${icon(micIcon)}<span>Ask with Voice</span>
      </button>
    </div>
  `;

  let selectedLang = config.default || langs[0] || "en-IN";
  let currentState = "idle"; // idle | recording | processing | speaking | error
  let recorder = null;
  let activeStream = null;
  let audioChunks = [];
  let maxRecordTimer = null;
  let activeAbort = null;
  let activeAudio = null;
  let conversationHistory = [];

  const panel = shadow.getElementById("svw-panel");
  const fab = shadow.getElementById("svw-fab");
  const closeBtn = shadow.getElementById("svw-close");
  const langsEl = shadow.getElementById("svw-langs");
  const bodyEl = shadow.getElementById("svw-body");
  const greetingEl = shadow.getElementById("svw-greeting");
  const statusEl = shadow.getElementById("svw-status");
  const inputEl = shadow.getElementById("svw-input");
  const micBtn = shadow.getElementById("svw-mic");

  // Insert greeting strictly as textContent to prevent XSS.
  greetingEl.textContent = greeting;
  if (config.name) {
    const brand = shadow.querySelector(".svw-brand");
    brand.lastChild.textContent = " " + config.name;
    if (config.avatar && /^https:\/\//.test(config.avatar)) {
      const avatar = new Image(26,26);
      avatar.referrerPolicy = "no-referrer";
      avatar.alt = "";
      avatar.style.borderRadius = "50%";
      avatar.src = config.avatar;
      brand.prepend(avatar);
    }
    greetingEl.lang = config.greeting_language;
    greetingEl.hidden = config.greeting === false;
    if (config.width) panel.style.width = Number(config.width) + "px";
    if (config.auto_open) openConversation();
    if (config.launcher === "Compact") {
      fab.querySelector("span").hidden = true;
      fab.setAttribute("aria-label","Open " + config.name);
    }
    if (config.microphone === false) micBtn.style.display = "none";
    statusEl.textContent = config.microphone === false ? "Type and press Enter" : config.permission || "Click the mic or type";
    if (config.accent) micBtn.style.background = sanitizeColor(config.accent);
    if (config.theme === "light" || (config.theme === "system" && matchMedia("(prefers-color-scheme: light)").matches)) {
      const style = document.createElement("style");
      style.textContent = `
        .svw-panel,.svw-input,.svw-lang {background:white;color:#222336;border-color:#dddde5}
        .svw-head,.svw-foot,.svw-msg {background:#f3f4fa;color:#222336;border-color:#dddde5}
        .svw-langs {border-color:#dddde5}
        .svw-close,.svw-status {color:#54566a}
        .svw-lang.active {color:#202138}
        .svw-status.error {color:#a42e17}`;
      shadow.appendChild(style);
    }
  }

  function setState(nextState, statusText) {
    currentState = nextState;
    panel.setAttribute("data-state", nextState);
    micBtn.classList.remove("recording", "processing", "speaking");
    statusEl.classList.toggle("error", nextState === "error");

    if (nextState === "recording") {
      micBtn.classList.add("recording");
      micBtn.disabled = false;
      micBtn.title = "Click to stop and send";
      micBtn.setAttribute("aria-label", "Stop recording and send");
      micBtn.innerHTML = icon('<rect x="5" y="5" width="14" height="14" rx="3" fill="currentColor"/>');
    } else if (nextState === "processing") {
      micBtn.classList.add("processing");
      micBtn.disabled = true;
      micBtn.title = "Processing...";
      micBtn.setAttribute("aria-label", "Processing question");
      micBtn.textContent = "…";
    } else if (nextState === "speaking") {
      micBtn.classList.add("speaking");
      micBtn.disabled = false;
      micBtn.title = "Click to stop audio";
      micBtn.setAttribute("aria-label", "Stop playback");
      micBtn.innerHTML = icon('<path d="M11 4 5 9H2v6h3l6 5zM15 9a4 4 0 0 1 0 6M18 5a9 9 0 0 1 0 14"/>');
    } else {
      micBtn.disabled = false;
      micBtn.title = "Click to speak";
      micBtn.setAttribute("aria-label", "Start voice recording");
      micBtn.innerHTML = icon(micIcon);
    }

    if (typeof statusText === "string") {
      statusEl.textContent = statusText;
    }
  }

  function clearMaxRecordTimer() {
    if (maxRecordTimer !== null) {
      clearTimeout(maxRecordTimer);
      maxRecordTimer = null;
    }
  }

  function stopActiveStream() {
    if (activeStream) {
      activeStream.getTracks().forEach((t) => t.stop());
      activeStream = null;
    }
  }

  function stopActiveAudio() {
    if (activeAudio) {
      activeAudio.onended = null;
      activeAudio.onerror = null;
      try {
        activeAudio.pause();
      } catch (_) {}
      activeAudio = null;
    }
  }

  function pushHistory(role, content, languageCode) {
    const clean = String(content || "").trim();
    if (!clean) return;
    const entry = { role, content: clean.slice(0, 500) };
    if (languageCode && languageCode !== "unknown") {
      entry.language_code = languageCode;
    }
    conversationHistory.push(entry);
    if (conversationHistory.length > MAX_HISTORY_TURNS) {
      conversationHistory = conversationHistory.slice(-MAX_HISTORY_TURNS);
    }
  }

  function renderLangs() {
    langsEl.innerHTML = "";
    langs.forEach((code) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "svw-lang" + (code === selectedLang ? " active" : "");
      btn.textContent = LANG_LABELS[code] || code;
      btn.onclick = () => {
        selectedLang = code;
        renderLangs();
      };
      langsEl.appendChild(btn);
    });
  }
  renderLangs();

  function addMessage(text, who, citations, contact) {
    const div = document.createElement("div");
    div.className = "svw-msg " + who;
    div.textContent = text;

    if (
      contact &&
      (contact.email || (contact.socials && Object.keys(contact.socials).length))
    ) {
      const actions = document.createElement("div");
      actions.className = "svw-cites";
      if (contact.email) {
        const cleanEmail = String(contact.email).trim();
        if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
          const mail = document.createElement("a");
          mail.className = "svw-cite";
          mail.style.background = themeColor;
          mail.style.color = "#fff";
          mail.href = `mailto:${cleanEmail}`;
          mail.textContent = `Email ${cleanEmail}`;
          actions.appendChild(mail);
        }
      }
      if (contact.socials) {
        Object.entries(contact.socials)
          .slice(0, 2)
          .forEach(([label, href]) => {
            const safeHref = safeExternalUrl(href);
            if (!safeHref) return;
            const a = document.createElement("a");
            a.className = "svw-cite";
            a.href = safeHref;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            a.textContent = label.charAt(0).toUpperCase() + label.slice(1);
            actions.appendChild(a);
          });
      }
      if (actions.childNodes.length) div.appendChild(actions);
    }

    if (citations && citations.length) {
      const cites = document.createElement("div");
      cites.className = "svw-cites";
      citations.forEach((c) => {
        const rawUrl = c.url ? String(c.url) : "";
        const safeHref = rawUrl && !rawUrl.startsWith("doc://") ? safeExternalUrl(rawUrl) : null;
        if (!safeHref) {
          const span = document.createElement("span");
          span.className = "svw-cite";
          span.textContent = c.title || "Document";
          cites.appendChild(span);
          return;
        }
        const a = document.createElement("a");
        a.className = "svw-cite";
        a.href = safeHref;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.textContent = c.title || "Source";
        cites.appendChild(a);
      });
      div.appendChild(cites);
    }

    bodyEl.appendChild(div);
    bodyEl.scrollTop = bodyEl.scrollHeight;
  }

  async function askBackend(formData, submittedText) {
    // Abort any previous in-flight request
    if (activeAbort) {
      activeAbort.abort();
      activeAbort = null;
    }
    stopActiveAudio();

    const controller = new AbortController();
    activeAbort = controller;

    if (conversationHistory.length > 0) {
      formData.append(
        "conversation_history",
        JSON.stringify(conversationHistory.slice(-MAX_HISTORY_TURNS))
      );
    }

    setState("processing", "Listening & thinking...");

    try {
      const res = await fetch(`${apiUrl}/api/voice-ask`, {
        method: "POST",
        body: formData,
        signal: controller.signal,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      if (activeAbort !== controller) return;
      activeAbort = null;

      const userTurn = data.transcript || submittedText || "";
      if (data.transcript && formData.has("audio")) {
        addMessage(data.transcript, "user");
      }

      const answerText = data.answer || "No answer returned.";
      addMessage(answerText, "bot", data.citations, data.contact);

      const resolvedLang = data.language_code || selectedLang;
      if (userTurn) pushHistory("user", userTurn, resolvedLang);
      pushHistory("assistant", answerText, resolvedLang);

      const timing = data.latency_ms ? ` · ${data.latency_ms}ms` : "";
      const baseStatus = `Answered (${resolvedLang})${timing}`;

      if (data.audio_base64 && config.autoplay !== false) {
        try {
          const audio = new Audio(`data:audio/wav;base64,${data.audio_base64}`);
          activeAudio = audio;
          setState("speaking", `Speaking (${resolvedLang})${timing}`);
          audio.onended = () => {
            if (activeAudio !== audio) return;
            activeAudio = null;
            setState("idle", baseStatus);
          };
          audio.onerror = () => {
            if (activeAudio !== audio) return;
            activeAudio = null;
            setState("idle", `${baseStatus} · audio unavailable`);
          };
          audio.play().catch(() => {
            if (activeAudio !== audio) return;
            activeAudio = null;
            setState("idle", `${baseStatus} · audio blocked`);
          });
        } catch (_) {
          activeAudio = null;
          setState("idle", `${baseStatus} · audio unavailable`);
        }
      } else {
        setState("idle", baseStatus);
      }
    } catch (err) {
      if (err && err.name === "AbortError") {
        return;
      }
      if (activeAbort !== controller) return;
      activeAbort = null;
      setState("error", "Connection error — please try again");
      addMessage("Could not reach the voice service right now.", "bot");
    }
  }

  let session = 0;
  function openConversation() {
    panel.classList.add("open");
    window.addEventListener("pagehide", resetConversation);
  }

  function resetConversation() {
    window.removeEventListener("pagehide", resetConversation);
    session++;
    panel.classList.remove("open");
    activeAbort?.abort();
    activeAbort = null;
    stopActiveAudio();
    clearMaxRecordTimer();
    if (recorder) {
      recorder.onstop = recorder.ondataavailable = recorder.onerror = null;
      if (recorder.state !== "inactive") recorder.stop();
      recorder = null;
    }
    stopActiveStream();
    audioChunks = [];
    conversationHistory = [];
    inputEl.value = "";
    bodyEl.replaceChildren(greetingEl);
    selectedLang = config.default || langs[0] || "en-IN";
    renderLangs();
    setState("idle", "Ready");
  }

  fab.onclick = () => {
    if (panel.classList.contains("open")) resetConversation();
    else openConversation();
  };
  closeBtn.onclick = resetConversation;
  host.addEventListener("voicesoul:reset", resetConversation);

  inputEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && inputEl.value.trim()) {
      const text = inputEl.value.trim();
      inputEl.value = "";
      if (recorder && recorder.state === "recording") {
        clearMaxRecordTimer();
        recorder.onstop = () => stopActiveStream();
        try {
          recorder.stop();
        } catch (_) {
          stopActiveStream();
        }
      }
      addMessage(text, "user");
      const fd = new FormData();
      fd.append("site_id", siteId);
      fd.append("language_code", selectedLang);
      fd.append("text_query", text);
      askBackend(fd, text);
    }
  });

  micBtn.onclick = async () => {
    if (currentState === "speaking") {
      stopActiveAudio();
      setState("idle", "Ready · Click mic or type");
      return;
    }

    if (recorder && recorder.state === "recording") {
      clearMaxRecordTimer();
      setState("processing", "Processing audio...");
      try {
        recorder.stop();
      } catch (_) {
        stopActiveStream();
        setState("error", "Could not finish recording — please try again");
      }
      return;
    }

    if (currentState === "processing") return;

    if (
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      setState("error", "Mic not supported here — type your question instead");
      return;
    }

    stopActiveAudio();

    const startedIn = session;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (session !== startedIn || !host.isConnected) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      activeStream = stream;
      audioChunks = [];

      const chosenMime = pickRecorderMimeType();
      recorder = chosenMime
        ? new MediaRecorder(stream, { mimeType: chosenMime })
        : new MediaRecorder(stream);

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) audioChunks.push(e.data);
      };

      recorder.onerror = () => {
        clearMaxRecordTimer();
        stopActiveStream();
        setState("error", "Recording failed — please try again");
      };

      recorder.onstop = () => {
        clearMaxRecordTimer();
        const effectiveMime =
          (recorder && recorder.mimeType) || chosenMime || "audio/webm";
        const ext = audioExtensionForMime(effectiveMime);
        stopActiveStream();
        const blob = new Blob(audioChunks, { type: effectiveMime });
        audioChunks = [];
        if (blob.size < 200) {
          setState("error", "No audio captured — click mic and speak clearly");
          return;
        }
        const fd = new FormData();
        fd.append("site_id", siteId);
        fd.append("language_code", selectedLang);
        fd.append("audio", blob, `voice.${ext}`);
        askBackend(fd, "");
      };

      recorder.start();
      setState("recording", "Listening (max 30s)... click mic to stop");

      maxRecordTimer = setTimeout(() => {
        if (recorder && recorder.state === "recording") {
          setState("processing", "30s limit reached — sending audio...");
          try {
            recorder.stop();
          } catch (_) {
            stopActiveStream();
            setState("error", "Could not stop recording automatically");
          }
        }
      }, MAX_RECORDING_MS);
    } catch (err) {
      if (session !== startedIn) return;
      clearMaxRecordTimer();
      stopActiveStream();
      setState("error", "Mic permission denied — type your question instead");
    }
  };
})();
