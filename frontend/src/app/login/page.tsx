"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import {
  SegmentedControl,
  SegmentedControlItem,
} from "@astryxdesign/core/SegmentedControl";
import { VStack } from "@astryxdesign/core/Stack";
import { TextInput } from "@astryxdesign/core/TextInput";
import { AppFrame } from "@/components/AppFrame";
import { useApp } from "@/components/AppProvider";

export default function LoginPage() {
  const router = useRouter();
  const { login, register } = useApp();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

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
      router.push("/builder");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppFrame variant="surface">
      <section className="svw-page svw-container svw-login">
        <div className="svw-panel">
          <header className="svw-builder-header">
            <h1 className="svw-section-title">
              {mode === "login" ? "Welcome back" : "Create your account"}
            </h1>
            <p className="svw-section-sub">
              {mode === "login" ? "Sign in to manage your voice widgets." : "Set up a private workspace for your widgets."}
            </p>
          </header>
          <SegmentedControl
            label="Authentication mode"
            value={mode}
            onChange={(val) => {
              setMode(val === "register" ? "register" : "login");
              setError("");
            }}
            layout="fill"
          >
            <SegmentedControlItem value="login" label="Sign In" />
            <SegmentedControlItem value="register" label="Create Account" />
          </SegmentedControl>

          <form onSubmit={handleSubmit}>
            <VStack gap={3}>
              {mode === "register" && (
                <TextInput
                  label="Full Name"
                  value={name}
                  onChange={setName}
                  placeholder="Keval Parmar"
                  autoComplete="name"
                  width="100%"
                />
              )}
              <TextInput
                type="email"
                label="Email"
                value={email}
                onChange={setEmail}
                placeholder="you@domain.com"
                autoComplete="email"
                isRequired
                width="100%"
              />
              <TextInput
                type="password"
                label="Password"
                value={password}
                onChange={setPassword}
                placeholder="At least 6 characters"
                autoComplete={
                  mode === "login" ? "current-password" : "new-password"
                }
                isRequired
                width="100%"
              />

              {error && <Banner status="error" title={error} />}

              <Button
                type="submit"
                className="svw-control" variant="primary"
                width="100%"
                isLoading={submitting}
                label={mode === "login" ? "Sign In" : "Create Account"}
              />
            </VStack>
          </form>
        </div>
      </section>
    </AppFrame>
  );
}
