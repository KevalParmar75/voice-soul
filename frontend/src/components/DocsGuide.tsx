"use client";

import React, { useState } from "react";
import Link from "next/link";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import { Tab, TabList } from "@astryxdesign/core/TabList";
import { API_URL } from "./AppProvider";

const INSTALL_SNIPPETS: Record<string, { title: string; lang: string; code: string }> = {
  html: {
    title: "index.html",
    lang: "html",
    code: `<!-- Place right before </body> on any webpage -->
<script
  src="https://your-widget-host/widget.js"
  data-site-id="YOUR_SITE_ID"
  data-api-url="${API_URL}"
  data-langs="en-IN,hi-IN,ta-IN,te-IN"
  data-theme-color="#3333CC"
  data-position="bottom-right"
  data-greeting="Hi! Ask me anything about this website."
  async
></script>`,
  },
  nextjs: {
    title: "app/layout.tsx",
    lang: "tsx",
    code: `import Script from "next/script";

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        {children}
        <Script
          src="https://your-widget-host/widget.js"
          data-site-id="YOUR_SITE_ID"
          data-api-url="${API_URL}"
          data-langs="en-IN,hi-IN,ta-IN"
          data-theme-color="#3333CC"
          strategy="afterInteractive"
        />
      </body>
    </html>
  );
}`,
  },
  react: {
    title: "index.html (React / Vite)",
    lang: "html",
    code: `<!doctype html>
<html lang="en">
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
    <script
      src="https://your-widget-host/widget.js"
      data-site-id="YOUR_SITE_ID"
      data-api-url="${API_URL}"
      data-langs="en-IN,hi-IN,gu-IN"
      data-theme-color="#3333CC"
      async
    ></script>
  </body>
</html>`,
  },
};

const ATTRIBUTES = [
  { name: "data-site-id", desc: "Your assistant ID from Quick Builder or Studio." },
  { name: "data-studio", desc: "Add this attribute to load saved Studio settings. Omit it to use the inline options below." },
  { name: "data-api-url", desc: "Base URL of the voice API." },
  { name: "data-langs", desc: "Comma-separated BCP-47 language codes (e.g. en-IN,hi-IN,gu-IN)." },
  { name: "data-theme-color", desc: "Hex accent color used for the floating button." },
  { name: "data-position", desc: "Corner placement: bottom-right or bottom-left." },
  { name: "data-greeting", desc: "Opening message shown when visitors open the widget." },
];

export function DocsGuide() {
  const [tab, setTab] = useState("html");
  const active = INSTALL_SNIPPETS[tab];

  return (
    <section className="svw-container svw-page svw-page-stack">
      <header className="svw-builder-header">
        <h1 className="svw-section-title">Install your widget</h1>
        <p className="svw-section-sub">
          For saved settings, copy the embed from <Link href="/studio">Studio</Link> under Widget.
          For inline settings, choose a framework and replace the sample host and site ID.
        </p>
        <p className="svw-section-sub">
          Use the Vercel site origin for the script and the Render API origin for <code>data-api-url</code>.
          Add your website’s origin to <code>CORS_ORIGINS</code> on Render.
        </p>
      </header>
      <div className="svw-split">
        <div className="svw-panel">
          <TabList value={tab} onChange={setTab} hasDivider>
            <Tab value="html" label="HTML" />
            <Tab value="nextjs" label="Next.js" />
            <Tab value="react" label="React / Vite" />
          </TabList>
          <CodeBlock title={active.title} language={active.lang} code={active.code} width="100%" hasCopyButton />
          <div className="svw-actions">
            <Link href="/builder" className="svw-primary-link">Open Quick Builder</Link>
            <Link href="/demo">Try live demo</Link>
          </div>
        </div>
        <aside className="svw-reference">
          <h2>Script options</h2>
          <dl>
            {ATTRIBUTES.map(({ name, desc }) => (
              <div key={name}>
                <dt><code>{name}</code></dt>
                <dd>{desc}</dd>
              </div>
            ))}
          </dl>
        </aside>
      </div>
    </section>
  );
}
