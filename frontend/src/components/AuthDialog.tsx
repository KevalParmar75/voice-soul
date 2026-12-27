"use client";

import React, { useEffect, useState } from "react";
import { Banner } from "@astryxdesign/core/Banner";
import { Dialog } from "@astryxdesign/core/Dialog";
import { Eye, EyeOff, LockKeyhole, Mail, UserRound, X } from "lucide-react";
import { VoiceSoulLogo } from "./VoiceSoulLogo";
import "./auth.css";
import { useApp } from "./AppProvider";

export function AuthDialog() {
  const { isAuthDialogOpen, authDialogTab, closeAuthDialog, login, register } =
    useApp();
  const [mode, setMode] = useState<"login" | "register">(authDialogTab);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [visible, setVisible] = useState(false);
  const signingIn = mode === "login";

  useEffect(() => {
    setVisible(false);
    setMode(authDialogTab);
    setError("");
  }, [authDialogTab, isAuthDialogOpen]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(email, password, name);
      }
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      isOpen={isAuthDialogOpen}
      onOpenChange={(open) => {
        if (!open) closeAuthDialog();
      }}
      width={440}
      purpose="form"
      padding={0}
      className="svw-auth"
      aria-labelledby="auth-title"
    >
      <div className="auth-body">
        <header>
          <span aria-label="Voice Soul" role="img">
            <VoiceSoulLogo prefix="auth-" />
          </span>
          <button type="button" aria-label="Close" onClick={closeAuthDialog}>
            <X size={18} />
          </button>
        </header>
        <h2 id="auth-title">
          {signingIn ? "Welcome back" : "Create your workspace"}
        </h2>
        <p>
          {signingIn
            ? "Sign in to manage your voice assistants."
            : "Set up your account to build a voice assistant."}
        </p>
        <div
          className="auth-switch"
          role="group"
          aria-label="Authentication mode"
        >
          {(["login", "register"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              aria-pressed={mode === tab}
              disabled={submitting}
              onClick={() => {
                setMode(tab);
                setVisible(false);
                setError("");
              }}
            >
              {tab === "login" ? "Sign in" : "Create account"}
            </button>
          ))}
        </div>
        <form onSubmit={handleSubmit}>
          {!signingIn && (
            <label>
              Full name <small>(optional)</small>
              <span className="auth-field">
                <UserRound size={17} />
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Your name"
                  autoComplete="name"
                />
              </span>
            </label>
          )}
          <label>
            Email
            <span className="auth-field">
              <Mail size={17} />
              <input
                required
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                autoComplete="email"
              />
            </span>
          </label>
          <div>
            <label htmlFor="auth-password">Password</label>
            <span className="auth-field">
              <LockKeyhole size={17} />
              <input
                required
                id="auth-password"
                type={visible ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={
                  signingIn ? "Enter your password" : "At least 6 characters"
                }
                autoComplete={signingIn ? "current-password" : "new-password"}
              />
              <button
                type="button"
                aria-label={visible ? "Hide password" : "Show password"}
                onClick={() => setVisible(!visible)}
              >
                {visible ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </span>
          </div>
          {error && <Banner status="error" title={error} />}
          <button className="auth-submit" type="submit" disabled={submitting}>
            {submitting
              ? signingIn
                ? "Signing in…"
                : "Creating account…"
              : signingIn
                ? "Sign in"
                : "Create account"}
          </button>
        </form>
      </div>
    </Dialog>
  );
}
