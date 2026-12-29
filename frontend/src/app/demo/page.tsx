"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Check, Copy } from "lucide-react";
import { AppFrame } from "@/components/AppFrame";
import { API_URL } from "@/components/AppProvider";

const SAMPLE_PROMPTS = [
  {
    lang: "Odia",
    text: "PayFlow ରେ UPI ଶୁଳ୍କ କେତେ?",
  },
  {
    lang: "English",
    text: "What are PayFlow's UPI transaction fees and settlement speeds?",
  },
  {
    lang: "Hindi",
    text: "क्या PayFlow Tally और Zoho Books के साथ GST इनवॉइस एक्सपोर्ट करता है?",
  },
  {
    lang: "Tamil",
    text: "உடனடி செட்டில்மென்ட் கட்டணம் எவ்வளவு?",
  },
  {
    lang: "Telugu",
    text: "PayFlow కస్టమర్ సపోర్ట్ ఏ భాషలలో అందుబాటులో ఉంది?",
  },
];

export default function DemoSitePage() {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  useEffect(() => {
    const existing = document.getElementById("sarvam-voice-widget-host");
    if (existing) existing.remove();
    (window as unknown as Record<string, unknown>).__SARVAM_VOICE_WIDGET_LOADED__ = false;

    const script = document.createElement("script");
    script.src = "/widget.js";
    script.async = true;
    script.setAttribute("data-site-id", "demo-payflow");
    script.setAttribute("data-api-url", API_URL);
    script.setAttribute("data-langs", "en-IN,hi-IN,ta-IN,te-IN,kn-IN,bn-IN,od-IN");
    script.setAttribute("data-theme-color", "#3333CC");
    script.setAttribute("data-position", "bottom-right");
    script.setAttribute(
      "data-greeting",
      "Namaste! Ask me anything about PayFlow pricing, UPI settlements, or GST invoicing."
    );
    document.body.appendChild(script);

    return () => {
      script.remove();
      const host = document.getElementById("sarvam-voice-widget-host");
      host?.dispatchEvent(new Event("voicesoul:reset"));
      host?.remove();
      (window as unknown as Record<string, unknown>).__SARVAM_VOICE_WIDGET_LOADED__ = false;
    };
  }, []);

  const [copyError, setCopyError] = useState(false);
  async function copyPrompt(text: string, idx: number) {
    try {
      await navigator.clipboard.writeText(text);
      setCopyError(false);
      setCopiedIdx(idx);
      setTimeout(() => setCopiedIdx(null), 1500);
    } catch {
      setCopyError(true);
    }
  }

  return (
    <AppFrame>
      <section className="svw-container svw-page svw-page-stack">
        <header className="svw-builder-header">
          <h1 className="svw-section-title">Try the voice widget</h1>
          <p className="svw-section-sub">
            Open <strong>Ask with Voice</strong> in the bottom corner. Speak a question or paste one of these examples.
          </p>
        </header>
        <div className="svw-split">
          <section className="svw-panel svw-prompts">
            <h2>Questions to try</h2>
            {SAMPLE_PROMPTS.map(({ lang, text }, idx) => (
              <div key={lang}>
                <p><span>{lang}</span>{text}</p>
                <button type="button" aria-label={copiedIdx === idx ? "Copied" : `Copy ${lang} prompt`}
                  onClick={() => copyPrompt(text, idx)}>
                  {copiedIdx === idx ? <Check size={18} /> : <Copy size={18} />}
                </button>
              </div>
            ))}
            {copyError && <p role="alert">Copy unavailable. Select the question to copy it manually.</p>}
          </section>
          <aside className="svw-reference">
            <h2>PayFlow India</h2>
            <p>Sample website for UPI payments and GST invoicing.</p>
            <dl>
              <div><dt>UPI fees</dt><dd>Free up to &#8377;10 lakh per month, then 0.25% per transaction.</dd></div>
              <div><dt>Settlements</dt><dd>Standard payouts arrive the next day. The Growth plan offers payouts in under 15 seconds for &#8377;2 each, 24/7.</dd></div>
              <div><dt>GST invoices</dt><dd>Each payment generates an invoice with HSN/SAC codes. Export to Tally, Zoho Books, or ClearTax.</dd></div>
            </dl>
            <Link className="svw-primary-link" href="/builder">Create a widget</Link>
          </aside>
        </div>
      </section>
    </AppFrame>
  );
}
