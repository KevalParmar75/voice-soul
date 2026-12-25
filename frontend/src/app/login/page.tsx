"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { Layout, LayoutContent } from "@astryxdesign/core/Layout";
import { Section } from "@astryxdesign/core/Section";
import {
  SegmentedControl,
  SegmentedControlItem,
} from "@astryxdesign/core/SegmentedControl";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import { Lock } from "lucide-react";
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
      router.push("/#builder");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppFrame variant="surface">
      <Section variant="muted" paddingBlock={10}>
        <Layout contentWidth={460} padding={4} height="auto">
          <LayoutContent isScrollable={false} padding={0}>
            <Card padding={6} elevation="med">
              <VStack gap={5}>
                <VStack gap={2} hAlign="center">
                  <HStack gap={2} vAlign="center">
                    <Icon icon={Lock} color="accent" size="md" />
                    <Heading level={1} type="display-3">
                      {mode === "login" ? "Welcome back" : "Create workspace"}
                    </Heading>
                  </HStack>
                  <Text color="secondary" justify="center">
                    Sign in to access your private websites, voice configurations,
                    and embed snippets.
                  </Text>
                </VStack>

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
                      variant="primary"
                      width="100%"
                      isLoading={submitting}
                      label={mode === "login" ? "Sign In" : "Create Account"}
                    />
                  </VStack>
                </form>
              </VStack>
            </Card>
          </LayoutContent>
        </Layout>
      </Section>
    </AppFrame>
  );
}
