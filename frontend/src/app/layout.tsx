import "@astryxdesign/core/reset.css";
import "@astryxdesign/core/astryx.css";
import type { Metadata } from "next";
import { AppProvider } from "@/components/AppProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "Sarvam Voice Widget — One-Line Multilingual Voice Embed",
  description:
    "Drop one <script> tag on any website to add a multilingual Indic voice assistant powered by Sarvam AI (Saaras v4, Sarvam 105B, Bulbul v4-flash).",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <AppProvider>{children}</AppProvider>
      </body>
    </html>
  );
}
