"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Badge } from "@astryxdesign/core/Badge";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { Layout, LayoutContent } from "@astryxdesign/core/Layout";
import { List, ListItem } from "@astryxdesign/core/List";
import { Section } from "@astryxdesign/core/Section";
import { Spinner } from "@astryxdesign/core/Spinner";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import { ArrowLeft, Lock } from "lucide-react";
import { AppFrame } from "@/components/AppFrame";
import { API_URL, useApp } from "@/components/AppProvider";
import type { SiteRecord } from "@/components/WidgetBuilder";

export default function PreviewSitePage() {
  const params = useParams<{ siteId: string }>();
  const siteId = params?.siteId;
  const { user, isLoading: authLoading, authFetch, openAuthDialog } = useApp();

  const [site, setSite] = useState<SiteRecord | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (authLoading) return;
    if (!user) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const res = await authFetch(`/api/sites/${siteId}`);
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(data.detail || "Widget not found or access denied.");
        }
        if (!cancelled) setSite(data);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load widget.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [siteId, user, authLoading, authFetch]);

  useEffect(() => {
    if (!site) return;
    const existing = document.getElementById("sarvam-voice-widget-host");
    if (existing) existing.remove();
    (window as unknown as Record<string, unknown>).__SARVAM_VOICE_WIDGET_LOADED__ = false;

    const script = document.createElement("script");
    script.src = "/widget.js";
    script.async = true;
    script.setAttribute("data-site-id", site.id);
    script.setAttribute("data-api-url", API_URL);
    script.setAttribute("data-langs", site.languages.join(","));
    script.setAttribute("data-theme-color", site.theme_color || "#ea580c");
    script.setAttribute("data-position", site.position || "bottom-right");
    script.setAttribute("data-greeting", site.greeting || "Namaste! Ask me anything.");
    document.body.appendChild(script);

    return () => {
      script.remove();
      document.getElementById("sarvam-voice-widget-host")?.remove();
      (window as unknown as Record<string, unknown>).__SARVAM_VOICE_WIDGET_LOADED__ = false;
    };
  }, [site]);

  const origin =
    typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";

  return (
    <AppFrame variant="surface">
      <Section variant="muted" paddingBlock={10}>
        <Layout contentWidth={1040} padding={4} height="auto">
          <LayoutContent isScrollable={false} padding={0}>
            <VStack gap={6}>
              <HStack hAlign="between" vAlign="center" wrap="wrap" gap={3}>
                <Button
                  label="Back to Builder"
                  variant="secondary"
                  size="sm"
                  href="/#builder"
                  as={Link}
                  icon={<Icon icon={ArrowLeft} size="sm" />}
                />
                {site && <Badge variant="success" label="Private Preview Active" />}
              </HStack>

              {loading || authLoading ? (
                <Card padding={6}>
                  <HStack hAlign="center">
                    <Spinner size="md" label="Loading your private widget..." />
                  </HStack>
                </Card>
              ) : !user ? (
                <Card padding={6}>
                  <VStack gap={3} hAlign="start">
                    <HStack gap={2} vAlign="center">
                      <Icon icon={Lock} color="accent" size="md" />
                      <Heading level={2}>Sign in required</Heading>
                    </HStack>
                    <Text color="secondary">
                      This preview belongs to a private workspace. Sign in with the
                      account that created it to inspect and test it.
                    </Text>
                    <Button
                      label="Sign In"
                      variant="primary"
                      onClick={() => openAuthDialog("login")}
                    />
                  </VStack>
                </Card>
              ) : error ? (
                <Banner status="error" title={error} />
              ) : site ? (
                <>
                  <VStack gap={2}>
                    <Heading level={1} type="display-2">
                      {site.name}
                    </Heading>
                    <Text color="secondary">
                      Your live widget is mounted in the corner of this page. Click the
                      floating voice button to test English, Hindi, or any language you
                      selected — with zero edits to your live website yet.
                    </Text>
                  </VStack>

                  <Card padding={5}>
                    <VStack gap={3}>
                      <Heading level={3}>Embed Tag for {site.name}</Heading>
                      <CodeBlock
                        title="Paste before </body>"
                        language="html"
                        width="100%"
                        hasCopyButton
                        code={`<script\n  src="${origin}/widget.js"\n  data-site-id="${site.id}"\n  data-api-url="${API_URL}"\n  data-langs="${site.languages.join(",")}"\n  data-theme-color="${site.theme_color}"\n  data-position="${site.position}"\n  data-greeting="${site.greeting}"\n  async\n></script>`}
                      />
                    </VStack>
                  </Card>

                  <Card padding={5}>
                    <VStack gap={3}>
                      <HStack hAlign="between" vAlign="center">
                        <Heading level={3}>Indexed Knowledge Chunks</Heading>
                        <Badge variant="neutral" label={String(site.chunks?.length || 0)} />
                      </HStack>
                      <List hasDividers density="compact" edge="flush">
                        {(site.chunks || []).map((c) => (
                          <ListItem
                            key={c.id}
                            label={c.title}
                            description={
                              <Text type="supporting" color="secondary">
                                {c.text}
                              </Text>
                            }
                          />
                        ))}
                      </List>
                    </VStack>
                  </Card>
                </>
              ) : null}
            </VStack>
          </LayoutContent>
        </Layout>
      </Section>
    </AppFrame>
  );
}
