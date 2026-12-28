"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AppShell } from "@astryxdesign/core/AppShell";
import { LogOut, Menu, Moon, Sun, X } from "lucide-react";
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
  const { user, colorMode, setColorMode, openAuthDialog, logout } = useApp();

  const studio = pathname === "/studio";
  const [menuOpen, setMenuOpen] = React.useState(false);
  const toggle = React.useRef<HTMLButtonElement>(null);
  const nav = React.useRef<HTMLElement>(null);

  React.useEffect(() => {
    if (!menuOpen) return;
    const dismiss = (event: Event) => {
      const target = event.target as Node;
      if (!nav.current?.contains(target) && !toggle.current?.contains(target)) {
        setMenuOpen(false);
      }
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
        toggle.current?.focus();
      }
    };
    const desktop = window.matchMedia("(min-width: 841px)");
    const close = () => setMenuOpen(false);
    desktop.addEventListener("change", close);
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    document.addEventListener("keydown", escape);
    return () => {
      desktop.removeEventListener("change", close);
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
      document.removeEventListener("keydown", escape);
    };
  }, [menuOpen]);
  const toggleMode = () => {
    setColorMode(colorMode === "dark" ? "light" : "dark");
  };

  return (
    <>
      <AppShell height="auto" variant={variant} contentPadding={0}>
        <header className="svw-nav">
          <div className="svw-container">
            <Link href="/" className="svw-brand" aria-label="Voice Soul home">
              <VoiceSoulLogo />
            </Link>
            <button
              ref={toggle}
              className="svw-menu-toggle"
              aria-label={menuOpen ? "Close navigation" : "Open navigation"}
              aria-expanded={menuOpen}
              aria-controls="primary-nav"
              onClick={() => setMenuOpen(!menuOpen)}
            >
              {menuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <nav ref={nav} id="primary-nav" aria-label="Primary navigation">
              {Object.entries({
                builder: "Quick Builder",
                docs: "Docs",
                demo: "Live demo",
                lab: "Lab",
                studio: "Studio",
              }).map(([path, label]) => (
                <Link
                  key={path}
                  onClick={() => setMenuOpen(false)}
                  href={`/${path}`}
                  aria-current={pathname === `/${path}` ? "page" : undefined}
                >
                  {label}
                </Link>
              ))}
            </nav>
            <button
              onClick={toggleMode}
              className="svw-theme-toggle"
              aria-label={`Switch to ${colorMode === "dark" ? "light" : "dark"} mode`}
            >
              {colorMode === "dark" ? <Sun size={19} /> : <Moon size={19} />}
            </button>
            {user ? (
              <button className="svw-signout" aria-label="Sign out" title={`Sign out of ${user.name}`} onClick={() => logout()}>
                <LogOut size={18} aria-hidden />
              </button>
            ) : (
              <button onClick={() => openAuthDialog("login")}>Sign in</button>
            )}
          </div>
        </header>
        {pathname === "/" ? (
          children
        ) : (
          <div className="svw-workspace">{children}</div>
        )}
      </AppShell>

      {!studio && (
        <footer className={pathname === "/" ? "svw-footer svw-footer-home" : "svw-footer"}>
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
      )}

      <AuthDialog />
    </>
  );
}
