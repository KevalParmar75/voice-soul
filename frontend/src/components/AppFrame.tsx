"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AppShell } from "@astryxdesign/core/AppShell";
import { Moon, Sun } from "lucide-react";
import { VoiceSoulLogo } from "./VoiceSoulLogo";
import { useApp } from "./AppProvider";
import { AuthDialog } from "./AuthDialog";

export function AppFrame({
  children,
  variant = "surface",
}: {
  children: React.ReactNode;
  variant?: "wash" | "surface" | "section" | "elevated";
}) {
  const pathname = usePathname();
  const {
    user,
    colorMode,
    setColorMode,
    openAuthDialog,
    logout,
  } = useApp();

  const toggleMode = () => {
    setColorMode(colorMode === "dark" ? "light" : "dark");
  };

  return (
    <>
      <AppShell
        height="auto"
        variant={variant}
        contentPadding={0}
      >
        <header className="svw-nav">
          <div className="svw-container">
            <Link href="/" className="svw-brand" aria-label="Voice Soul home"><VoiceSoulLogo /></Link>
            <nav aria-label="Primary navigation">
              {Object.entries({studio: "Studio", builder: "Builder", docs: "Docs", demo: "Live demo", lab: "Lab"}).map(([path, label]) => (
                <Link key={path} href={`/${path}`} aria-current={pathname === `/${path}` ? "page" : undefined}>{label}</Link>
              ))}
            </nav>
            <button onClick={toggleMode} aria-label={`Switch to ${colorMode === "dark" ? "light" : "dark"} mode`}>
              {colorMode === "dark" ? <Sun size={19}/> : <Moon size={19}/>}
            </button>
            {user ? <button title={user.name} onClick={() => logout()}>Sign out</button>
              : <button onClick={() => openAuthDialog("login")}>Sign in</button>}

          </div>
        </header>
        {pathname === "/" ? children : <div className="svw-workspace">{children}</div>}
      </AppShell>

      <footer className="svw-footer">
        <div className="svw-footer-inner">
          <div className="svw-footer-meta">
            <p className="svw-footer-copy">
              © 2026 Keval Parmar. All rights reserved.
            </p>
            <p className="svw-footer-sub">Powered by Sarvam AI</p>
          </div>
          <nav className="svw-footer-links" aria-label="Footer">
            <Link className="svw-footer-link" href="/docs">
              Developer docs
            </Link>
            <Link className="svw-footer-link" href="/demo">
              Live demo
            </Link>
          </nav>
        </div>
      </footer>

      <AuthDialog />
    </>
  );
}
