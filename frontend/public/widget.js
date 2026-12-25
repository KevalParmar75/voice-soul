(function () {
  if (window.__SARVAM_VOICE_WIDGET_LOADED__) return;
  window.__SARVAM_VOICE_WIDGET_LOADED__ = true;

  const scripts = document.querySelectorAll('script[src*="widget.js"]');
  const script = document.currentScript || scripts[scripts.length - 1];

  const siteId = script?.getAttribute("data-site-id") || "demo-payflow";
  const apiUrl = (
    script?.getAttribute("data-api-url") || "http://localhost:8000"
  ).replace(/\/+$/, "");
  const themeColor = script?.getAttribute("data-theme-color") || "#ea580c";
  const position = script?.getAttribute("data-position") || "bottom-right";
  const langs = (script?.getAttribute("data-langs") || "en-IN,hi-IN,ta-IN,te-IN")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const greeting =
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
  };

  const host = document.createElement("div");
  host.id = "sarvam-voice-widget-host";
  document.body.appendChild(host);
  const shadow = host.attachShadow({ mode: "open" });

  const isLeft = position === "bottom-left";
  shadow.innerHTML = `
    <style>
      :host { all: initial; font-family: "Plus Jakarta Sans", system-ui, -apple-system, sans-serif; }
      .svw-root { position: fixed; bottom: 24px; ${isLeft ? "left: 24px;" : "right: 24px;"} z-index: 2147483647; display: flex; flex-direction: column; align-items: ${isLeft ? "flex-start" : "flex-end"}; gap: 12px; }
      .svw-panel { width: 340px; max-width: calc(100vw - 32px); background: #0f1115; color: #f4f4f5; border: 1px solid #27272a; border-radius: 18px; box-shadow: 0 20px 50px rgba(0,0,0,0.45); overflow: hidden; display: none; flex-direction: column; }
      .svw-panel.open { display: flex; animation: svw-pop 0.18s ease-out; }
      @keyframes svw-pop { from { opacity: 0; transform: translateY(8px) scale(0.97); } to { opacity: 1; transform: translateY(0) scale(1); } }
      .svw-head { padding: 14px 16px; background: #16181d; border-bottom: 1px solid #27272a; display: flex; align-items: center; justify-content: space-between; }
      .svw-brand { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14px; }
      .svw-dot { width: 8px; height: 8px; border-radius: 999px; background: ${themeColor}; box-shadow: 0 0 10px ${themeColor}; }
      .svw-close { background: none; border: none; color: #a1a1aa; cursor: pointer; font-size: 18px; line-height: 1; padding: 2px 6px; border-radius: 6px; }
      .svw-close:hover { background: #27272a; color: #fff; }
      .svw-langs { display: flex; flex-wrap: wrap; gap: 6px; padding: 10px 16px; border-bottom: 1px solid #1f2229; }
      .svw-lang { font-size: 11px; padding: 4px 10px; border-radius: 999px; border: 1px solid #27272a; background: #181a20; color: #d4d4d8; cursor: pointer; }
      .svw-lang.active { border-color: ${themeColor}; background: ${themeColor}22; color: #fff; font-weight: 600; }
      .svw-body { padding: 16px; display: flex; flex-direction: column; gap: 10px; max-height: 280px; overflow-y: auto; font-size: 13px; line-height: 1.5; }
      .svw-msg { padding: 10px 12px; border-radius: 12px; background: #181a20; border: 1px solid #27272a; }
      .svw-msg.user { background: ${themeColor}22; border-color: ${themeColor}55; align-self: flex-end; max-width: 90%; }
      .svw-msg.bot { align-self: flex-start; max-width: 95%; }
      .svw-cites { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
      .svw-cite { font-size: 10px; padding: 2px 7px; border-radius: 6px; background: #27272a; color: #d4d4d8; text-decoration: none; }
      .svw-cite:hover { color: #fff; background: #3f3f46; }
      .svw-foot { padding: 12px 14px; border-top: 1px solid #27272a; display: flex; align-items: center; gap: 8px; background: #16181d; }
      .svw-input { flex: 1; background: #0f1115; border: 1px solid #27272a; color: #f4f4f5; border-radius: 10px; padding: 8px 10px; font-size: 13px; outline: none; }
      .svw-input:focus { border-color: ${themeColor}; }
      .svw-mic { width: 38px; height: 38px; border-radius: 999px; border: none; background: ${themeColor}; color: #fff; cursor: pointer; display: flex; align-items: center; justify-content: center; flex-shrink: 0; font-size: 16px; transition: transform 0.12s; }
      .svw-mic:hover { transform: scale(1.05); }
      .svw-mic.recording { background: #ef4444; animation: svw-pulse 1s infinite; }
      @keyframes svw-pulse { 0%,100% { box-shadow: 0 0 0 0 rgba(239,68,68,0.6); } 50% { box-shadow: 0 0 0 10px rgba(239,68,68,0); } }
      .svw-fab { height: 54px; padding: 0 20px; border-radius: 999px; border: none; background: ${themeColor}; color: #fff; font-weight: 600; font-size: 14px; cursor: pointer; box-shadow: 0 10px 30px ${themeColor}66; display: flex; align-items: center; gap: 8px; transition: transform 0.15s; }
      .svw-fab:hover { transform: translateY(-2px); }
      .svw-status { font-size: 11px; color: #a1a1aa; padding: 0 16px 8px; }
    </style>
    <div class="svw-root">
      <div class="svw-panel" id="svw-panel">
        <div class="svw-head">
          <div class="svw-brand"><span class="svw-dot"></span> Sarvam Voice</div>
          <button class="svw-close" id="svw-close" aria-label="Close">×</button>
        </div>
        <div class="svw-langs" id="svw-langs"></div>
        <div class="svw-body" id="svw-body">
          <div class="svw-msg bot">${greeting}</div>
        </div>
        <div class="svw-status" id="svw-status">Ready · Click mic or type</div>
        <div class="svw-foot">
          <input class="svw-input" id="svw-input" type="text" placeholder="Ask a question..." />
          <button class="svw-mic" id="svw-mic" title="Hold or click to speak">🎤</button>
        </div>
      </div>
      <button class="svw-fab" id="svw-fab">
        <span>🎙️</span><span>Ask with Voice</span>
      </button>
    </div>
  `;

  let selectedLang = langs[0] || "en-IN";
  let recorder = null;
  let audioChunks = [];

  const panel = shadow.getElementById("svw-panel");
  const fab = shadow.getElementById("svw-fab");
  const closeBtn = shadow.getElementById("svw-close");
  const langsEl = shadow.getElementById("svw-langs");
  const bodyEl = shadow.getElementById("svw-body");
  const statusEl = shadow.getElementById("svw-status");
  const inputEl = shadow.getElementById("svw-input");
  const micBtn = shadow.getElementById("svw-mic");

  function renderLangs() {
    langsEl.innerHTML = "";
    langs.forEach((code) => {
      const btn = document.createElement("button");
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
    if (contact && (contact.email || (contact.socials && Object.keys(contact.socials).length))) {
      const actions = document.createElement("div");
      actions.className = "svw-cites";
      if (contact.email) {
        const mail = document.createElement("a");
        mail.className = "svw-cite";
        mail.style.background = themeColor;
        mail.style.color = "#fff";
        mail.href = `mailto:${contact.email}`;
        mail.textContent = `Email ${contact.email}`;
        actions.appendChild(mail);
      }
      if (contact.socials) {
        Object.entries(contact.socials).slice(0, 2).forEach(([label, href]) => {
          const a = document.createElement("a");
          a.className = "svw-cite";
          a.href = href;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          a.textContent = label.charAt(0).toUpperCase() + label.slice(1);
          actions.appendChild(a);
        });
      }
      div.appendChild(actions);
    }
    if (citations && citations.length) {
      const cites = document.createElement("div");
      cites.className = "svw-cites";
      citations.forEach((c) => {
        if (!c.url || String(c.url).startsWith("doc://")) {
          const span = document.createElement("span");
          span.className = "svw-cite";
          span.textContent = c.title || "Document";
          cites.appendChild(span);
          return;
        }
        const a = document.createElement("a");
        a.className = "svw-cite";
        a.href = c.url;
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

  async function askBackend(formData) {
    statusEl.textContent = "Listening & thinking...";
    try {
      const res = await fetch(`${apiUrl}/api/voice-ask`, {
        method: "POST",
        body: formData,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.transcript && formData.has("audio")) {
        addMessage(data.transcript, "user");
      }
      addMessage(data.answer, "bot", data.citations, data.contact);
      if (data.audio_base64) {
        const audio = new Audio(`data:audio/wav;base64,${data.audio_base64}`);
        audio.play().catch(() => {});
      }
      const timing = data.latency_ms ? ` · ${data.latency_ms}ms` : "";
      statusEl.textContent = `Answered (${data.language_code})${timing}`;
    } catch (err) {
      statusEl.textContent = "Connection error — please try again";
      addMessage("Could not reach the voice service right now.", "bot");
    }
  }

  fab.onclick = () => panel.classList.toggle("open");
  closeBtn.onclick = () => panel.classList.remove("open");

  inputEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && inputEl.value.trim()) {
      const text = inputEl.value.trim();
      inputEl.value = "";
      addMessage(text, "user");
      const fd = new FormData();
      fd.append("site_id", siteId);
      fd.append("language_code", selectedLang);
      fd.append("text_query", text);
      askBackend(fd);
    }
  });

  micBtn.onclick = async () => {
    if (recorder && recorder.state === "recording") {
      recorder.stop();
      micBtn.classList.remove("recording");
      statusEl.textContent = "Processing audio...";
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioChunks = [];
      recorder = new MediaRecorder(stream);
      recorder.ondataavailable = (e) => audioChunks.push(e.data);
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunks, { type: "audio/webm" });
        const fd = new FormData();
        fd.append("site_id", siteId);
        fd.append("language_code", selectedLang);
        fd.append("audio", blob, "voice.webm");
        askBackend(fd);
      };
      recorder.start();
      micBtn.classList.add("recording");
      statusEl.textContent = "Listening... click mic to stop";
    } catch (err) {
      statusEl.textContent = "Mic permission denied — type your question instead";
    }
  };
})();
