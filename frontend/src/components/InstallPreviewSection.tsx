"use client";

import React, { useEffect, useState } from "react";
import { Mic } from "lucide-react";

const SCRIPT_TAG = `<script src="https://your-site/widget.js" data-site-id="my-site" async></script>`;

export function InstallPreviewSection() {
  const [typed, setTyped] = useState(SCRIPT_TAG);
  const [showWidget, setShowWidget] = useState(true);

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) {
      setTyped(SCRIPT_TAG);
      setShowWidget(true);
      return;
    }

    setTyped("");
    setShowWidget(false);
    let idx = 0;
    const timer = window.setInterval(() => {
      idx += 2;
      if (idx >= SCRIPT_TAG.length) {
        setTyped(SCRIPT_TAG);
        setShowWidget(true);
        window.clearInterval(timer);
      } else {
        setTyped(SCRIPT_TAG.slice(0, idx));
      }
    }, 28);

    return () => window.clearInterval(timer);
  }, []);

  return (
    <section className="svw-section svw-section--alt" aria-labelledby="svw-install-heading">
      <div className="svw-container svw-stack-lg">
        <div className="svw-section-header">
          <h2 id="svw-install-heading" className="svw-section-title">
            One line, and it’s live.
          </h2>
          <p className="svw-section-sub">
            Drop a single script tag into your HTML, Next.js, or React site.
          </p>
        </div>

        <div className="svw-install-grid">
          <div className="svw-code-window">
            <div className="svw-code-bar">index.html</div>
            <pre className="svw-code-pre">
              <code>
                {`<body>\n  ...\n  ${typed}`}
                {!showWidget && <span className="svw-caret" aria-hidden="true">|</span>}
                {`\n</body>`}
              </code>
            </pre>
          </div>

          <div className="svw-mock-browser svw-sample" aria-label="Sample website preview">
            <div className="svw-mock-bar">
              <span className="svw-mock-url">example.in</span>
            </div>
            <div className="svw-builder-preview-body">
              {showWidget && (
                <>
                  <div className="svw-preview-bubble">
                    <span className="svw-preview-bubble-lang">
                      en-IN · hi-IN · gu-IN
                    </span>
                    <p className="svw-preview-bubble-text">
                      Hi! Ask me anything about this website.
                    </p>
                  </div>
                  <div
                    className="svw-preview-fab is-right"
                    style={{ backgroundColor: "#3333CC", color: "#F4F5FA" }}
                    aria-hidden="true"
                  >
                    <Mic size={14} strokeWidth={2.3} />
                    <span>Ask with Voice</span>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
