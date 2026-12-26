"use client";

import React, { useEffect, useState } from "react";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Dialog, DialogHeader } from "@astryxdesign/core/Dialog";
import {
  SegmentedControl,
  SegmentedControlItem,
} from "@astryxdesign/core/SegmentedControl";
import { VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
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

  useEffect(() => {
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
      padding={5}
    >
      <VStack gap={4}>
        <DialogHeader
          title={mode === "login" ? "Sign in to your workspace" : "Create a private workspace"}
          subtitle="Your websites and voice widgets stay strictly private to your account."
          onOpenChange={(open) => {
            if (!open) closeAuthDialog();
          }}
        />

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
              placeholder={mode === "register" ? "At least 6 characters" : "Enter password"}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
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

            <Text type="supporting" color="secondary" justify="center">
              Your widgets stay private to your account.
            </Text>
          </VStack>
        </form>
      </VStack>
    </Dialog>
  );
}
