"use client";

import React from "react";
import { Volume2 } from "lucide-react";

const STEPS = [
  {
    step: "01",
    label: "Spoken question",
    lang: "ગુજરાતી",
    scriptClass: "svw-script-gu",
    text: "“PayFlow માં UPI ફી કેટલી છે?”",
    note: "A visitor taps the button and asks naturally in Gujarati.",
    tone: "default",
  },
  {
    step: "02",
    label: "Transcript",
    lang: "English meaning",
    scriptClass: "svw-script-en",
    text: "“What are PayFlow’s UPI fees?”",
    note: "Detected, transcribed, and matched to the exact pricing page.",
    tone: "default",
  },
  {
    step: "03",
    label: "Spoken answer",
    lang: "ગુજરાતી",
    scriptClass: "svw-script-gu",
    text: "“દર મહિને ₹10 લાખ સુધી UPI ફી 0% છે. ત્યારબાદ દરેક ટ્રાન્ઝેક્શન પર 0.25% લાગે છે.”",
    note: "Grounded answer synthesized back in Gujarati.",
    tone: "speaking",
  },
];

export function StorySection({
  sectionRef,
}: {
  sectionRef?: React.RefObject<HTMLElement | null>;
}) {
  return (
    <section
      ref={sectionRef}
      className="svw-story"
      aria-labelledby="svw-story-heading"
    >
      <div className="svw-container svw-story-inner">
        <div className="svw-story-header">
          <span className="svw-pill-label">Example</span>
          <h2 id="svw-story-heading" className="svw-section-title">
            One question, start to finish.
          </h2>
          <p className="svw-section-sub">
            From spoken Gujarati to a grounded spoken reply — no autoplay audio.
          </p>
        </div>

        <ol className="svw-story-steps">
          {STEPS.map((item) => (
            <li
              key={item.step}
              className={`svw-story-step ${
                item.tone === "speaking" ? "is-speaking" : ""
              }`}
              data-story-step={item.step}
            >
              <div className="svw-story-step-top">
                <span className="svw-story-num">{item.step}</span>
                <span className="svw-story-step-label">{item.label}</span>
                <span className={`svw-story-lang ${item.scriptClass}`}>
                  {item.lang}
                </span>
              </div>
              <p className={`svw-story-quote ${item.scriptClass}`}>
                {item.tone === "speaking" && (
                  <Volume2
                    size={20}
                    className="svw-inline-icon"
                    aria-hidden="true"
                  />
                )}
                {item.text}
              </p>
              <p className="svw-story-note">{item.note}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
