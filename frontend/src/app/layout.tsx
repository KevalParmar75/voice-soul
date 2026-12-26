import "@astryxdesign/core/reset.css";
import "@astryxdesign/core/astryx.css";
import type { Metadata } from "next";
import { AppProvider } from "@/components/AppProvider";
import { GOOGLE_FONTS_HREF } from "@/lib/fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "Voice Soul — One-Line Multilingual Voice Embed",
  description:
    "Drop one <script> tag on any website to add a multilingual Indic voice assistant powered by Sarvam AI.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: `
          try {
            const mode = localStorage.getItem("svw_color_mode");
            document.documentElement.dataset.svwMode =
              mode === "dark" || (mode === "system" && matchMedia("(prefers-color-scheme: dark)").matches)
                ? "dark" : "light";
          } catch {}
        ` }} />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link rel="stylesheet" href={GOOGLE_FONTS_HREF} />
      </head>
      <body>
        <AppProvider>{children}</AppProvider>
      </body>
    </html>
  );
}
