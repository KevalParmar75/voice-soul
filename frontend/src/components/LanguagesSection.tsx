"use client";

import React, { useState } from "react";

export const LANGUAGES = [
  {
    code: "en-IN",
    native: "English",
    scriptClass: "svw-script-en",
    greeting: "Hi! Ask me anything about this website.",
  },
  {
    code: "hi-IN",
    native: "हिन्दी",
    scriptClass: "svw-script-hi",
    greeting: "नमस्ते! इस वेबसाइट के बारे में कुछ भी पूछें।",
  },
  {
    code: "ta-IN",
    native: "தமிழ்",
    scriptClass: "svw-script-ta",
    greeting: "வணக்கம்! இந்த இணையதளத்தைப் பற்றி எதையும் கேளுங்கள்.",
  },
  {
    code: "te-IN",
    native: "తెలుగు",
    scriptClass: "svw-script-te",
    greeting: "నమస్కారం! ఈ వెబ్‌సైట్ గురించి ఏదైనా అడగండి.",
  },
  {
    code: "kn-IN",
    native: "ಕನ್ನಡ",
    scriptClass: "svw-script-kn",
    greeting: "ನಮಸ್ಕಾರ! ಈ ವೆಬ್‌ಸೈಟ್ ಬಗ್ಗೆ ಏನಾದರೂ ಕೇಳಿ.",
  },
  {
    code: "bn-IN",
    native: "বাংলা",
    scriptClass: "svw-script-bn",
    greeting: "নমস্কার! এই ওয়েবসাইট সম্পর্কে যেকোনো প্রশ্ন করুন।",
  },
  {
    code: "ml-IN",
    native: "മലയാളം",
    scriptClass: "svw-script-ml",
    greeting: "നമസ്കാരം! ഈ വെബ്സൈറ്റിനെക്കുറിച്ച് എന്തും ചോദിക്കൂ.",
  },
  {
    code: "mr-IN",
    native: "मराठी",
    scriptClass: "svw-script-mr",
    greeting: "नमस्कार! या वेबसाइटबद्दल काहीही विचारा.",
  },
  {
    code: "gu-IN",
    native: "ગુજરાતી",
    scriptClass: "svw-script-gu",
    greeting: "નમસ્તે! આ વેબસાઇટ વિશે કંઈ પણ પૂછો.",
  },
  {
    code: "pa-IN",
    native: "ਪੰਜਾਬੀ",
    scriptClass: "svw-script-pa",
    greeting: "ਸਤ ਸ੍ਰੀ ਅਕਾਲ! ਇਸ ਵੈੱਬਸਾਈਟ ਬਾਰੇ ਕੁਝ ਵੀ ਪੁੱਛੋ।",
  },
  {
    code: "od-IN",
    native: "ଓଡ଼ିଆ (Odia)",
    scriptClass: "svw-script-od",
    greeting: "ନମସ୍କାର! ଏହି ୱେବସାଇଟ୍ ବିଷୟରେ ମୋତେ କିଛି ବି ପଚାରନ୍ତୁ।",
  },
];

export function LanguagesSection() {
  const [selectedCode, setSelectedCode] = useState("gu-IN");
  const active =
    LANGUAGES.find((l) => l.code === selectedCode) || LANGUAGES[0];

  return (
    <section id="languages" className="svw-section" aria-labelledby="svw-languages-heading">
      <div className="svw-container svw-stack-lg">
        <div className="svw-section-header">
          <h2 id="svw-languages-heading" className="svw-section-title">
            One widget, {LANGUAGES.length} languages.
          </h2>
          <p className="svw-section-sub">
            Select a language to preview how your widget greets visitors.
          </p>
        </div>

        <div className="svw-lang-grid" role="group" aria-label="Choose a language">
          {LANGUAGES.map((lang) => {
            const isSelected = lang.code === selectedCode;
            return (
              <button
                key={lang.code}
                type="button"
                className={`svw-lang-tile ${lang.scriptClass} ${
                  isSelected ? "is-selected" : ""
                }`}
                aria-pressed={isSelected}
                onClick={() => setSelectedCode(lang.code)}
              >
                {lang.native}
              </button>
            );
          })}
        </div>

        <div className="svw-greeting-card" aria-live="polite">
          <span className="svw-greeting-meta">
            Sample greeting · {active.code}
          </span>
          <p className={`svw-greeting-text ${active.scriptClass}`}>
            “{active.greeting}”
          </p>
        </div>
      </div>
    </section>
  );
}
