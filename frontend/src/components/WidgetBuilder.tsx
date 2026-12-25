"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import { Divider } from "@astryxdesign/core/Divider";
import { Grid } from "@astryxdesign/core/Grid";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { IconButton } from "@astryxdesign/core/IconButton";
import { List, ListItem } from "@astryxdesign/core/List";
import { Section } from "@astryxdesign/core/Section";
import { Selector } from "@astryxdesign/core/Selector";
import { Spinner } from "@astryxdesign/core/Spinner";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import { TextArea } from "@astryxdesign/core/TextArea";
import { TextInput } from "@astryxdesign/core/TextInput";
import { ToggleButton } from "@astryxdesign/core/ToggleButton";
import { Check, ExternalLink, Lock, Plus, Trash2 } from "lucide-react";
import { API_URL, useApp } from "./AppProvider";

const ALL_LANGUAGES = [
  { code: "en-IN", label: "English" },
  { code: "hi-IN", label: "Hindi" },
  { code: "ta-IN", label: "Tamil" },
  { code: "te-IN", label: "Telugu" },
  { code: "kn-IN", label: "Kannada" },
  { code: "bn-IN", label: "Bengali" },
  { code: "ml-IN", label: "Malayalam" },
  { code: "mr-IN", label: "Marathi" },
  { code: "gu-IN", label: "Gujarati" },
  { code: "pa-IN", label: "Punjabi" },
];

const VOICE_OPTIONS = [
  { value: "ishita_en_customer", label: "Ishita · English" },
  { value: "roopa_hi_conversational", label: "Roopa · Hindi" },
  { value: "ishita_enhi_customer", label: "Ishita · Hinglish" },
  { value: "nila_ta_customer", label: "Nila · Tamil" },
  { value: "sravani_te_companion", label: "Sravani · Telugu" },
  { value: "sahana_kn_customer", label: "Sahana · Kannada" },
  { value: "arnab_bn_conversation", label: "Arnab · Bengali" },
  { value: "ishita_mr_conversational", label: "Ishita · Marathi" },
];

const POSITION_OPTIONS = [
  { value: "bottom-right", label: "Bottom right" },
  { value: "bottom-left", label: "Bottom left" },
];

const ACCENT_OPTIONS = [
  { value: "#ea580c", label: "Saffron" },
  { value: "#18181b", label: "Charcoal" },
  { value: "#2563eb", label: "Blue" },
  { value: "#059669", label: "Emerald" },
  { value: "#7c3aed", label: "Violet" },
];

export type SiteSection = {
  id: string;
  category?: string;
  title: string;
  url?: string;
  summary?: string;
  facts?: string[];
  keywords?: string[];
  text?: string;
};

export type SiteRecord = {
  id: string;
  name: string;
  url: string;
  description: string;
  languages: string[];
  voice: string;
  greeting: string;
  theme_color: string;
  position: string;
  created_at?: string;
  meta?: {
    tagline?: string;
    sitemap_found?: boolean;
    pages_discovered?: number;
    pages_crawled?: number;
    page_urls?: string[];
    fetcher?: string;
  };
  keyterms?: string[];
  contact?: {
    email?: string | null;
    socials?: Record<string, string>;
  };
  sections?: SiteSection[];
  pages?: {
    id: string;
    url: string;
    title: string;
    category?: string;
    summary?: string;
    key_points?: string[];
    keywords?: string[];
    faqs?: { q: string; a: string; url?: string }[];
  }[];
  faqs?: { q: string; a: string; url?: string }[];
  chunks?: { id: string; title: string; url: string; text: string }[];
};

export function WidgetBuilder() {
  const { user, isLoading, authFetch, openAuthDialog } = useApp();

  const [sites, setSites] = useState<SiteRecord[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [rawText, setRawText] = useState("");
  const [greeting, setGreeting] = useState("Hi! Ask me anything about this website.");
  const [langs, setLangs] = useState<string[]>(["en-IN", "hi-IN", "ta-IN"]);
  const [voice, setVoice] = useState<string>("ishita_en_customer");
  const [position, setPosition] = useState<string>("bottom-right");
  const [themeColor, setThemeColor] = useState<string>("#ea580c");
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  const loadMySites = useCallback(async () => {
    if (!user) {
      setSites([]);
      setSelectedId(null);
      return;
    }
    const res = await authFetch("/api/sites");
    if (res.ok) {
      const data = await res.json();
      const list: SiteRecord[] = data.sites || [];
      setSites(list);
      setSelectedId((prev) =>
        prev && list.some((s) => s.id === prev) ? prev : list[0]?.id || null
      );
    }
  }, [user, authFetch]);

  useEffect(() => {
    loadMySites();
  }, [loadMySites]);

  function toggleLang(code: string) {
    setLangs((prev) =>
      prev.includes(code)
        ? prev.length > 1
          ? prev.filter((c) => c !== code)
          : prev
        : [...prev, code]
    );
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (!name.trim()) {
      setError("Enter a name for your site.");
      return;
    }
    setCreating(true);
    try {
      const res = await authFetch("/api/sites", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          url: url.trim(),
          raw_text: rawText.trim(),
          languages: langs,
          voice,
          greeting: greeting.trim() || "Hi! Ask me anything.",
          theme_color: themeColor,
          position,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Could not create widget.");
      }
      setName("");
      setUrl("");
      setRawText("");
      await loadMySites();
      setSelectedId(data.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create widget.");
    } finally {
      setCreating(false);
    }
  }

  async function handleDelete(id: string) {
    const res = await authFetch(`/api/sites/${id}`, { method: "DELETE" });
    if (res.ok) {
      await loadMySites();
    }
  }

  const activeSite = sites.find((s) => s.id === selectedId) || null;
  const origin =
    typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";

  const embedSnippet = activeSite
    ? `<script\n  src="${origin}/widget.js"\n  data-site-id="${activeSite.id}"\n  data-api-url="${API_URL}"\n  data-langs="${activeSite.languages.join(",")}"\n  data-theme-color="${activeSite.theme_color}"\n  data-position="${activeSite.position}"\n  data-greeting="${activeSite.greeting}"\n  async\n></script>`
    : "";

  return (
    <Section variant="muted" paddingBlock={10} paddingInline={6} dividers={["top", "bottom"]}>
      <VStack
        gap={6}
        maxWidth={1080}
        width="100%"
        id="builder"
        style={{ margin: "0 auto", paddingTop: "2rem", paddingBottom: "2rem" }}
      >
        <VStack gap={1.5}>
          <Heading level={2}>Widget builder</Heading>
          <Text color="secondary">
            Your websites are private to your account.
          </Text>
        </VStack>

        {isLoading ? (
          <Card padding={6}>
            <HStack hAlign="center">
              <Spinner size="md" label="Loading..." />
            </HStack>
          </Card>
        ) : !user ? (
          <Card padding={8}>
            <VStack gap={4} hAlign="center" maxWidth={480} style={{ margin: "0 auto" }}>
              <Icon icon={Lock} color="accent" size="lg" />
              <Heading level={3} justify="center">
                Sign in to create your widget
              </Heading>
              <Text color="secondary" justify="center">
                Each account gets a private workspace so only you can view,
                preview, and manage the sites you add.
              </Text>
              <HStack gap={3} wrap="wrap" hAlign="center">
                <Button
                  label="Create account"
                  variant="primary"
                  onClick={() => openAuthDialog("register")}
                />
                <Button
                  label="Sign in"
                  variant="secondary"
                  onClick={() => openAuthDialog("login")}
                />
              </HStack>
            </VStack>
          </Card>
        ) : (
          <Grid columns={{ minWidth: 340, max: 2 }} gap={6} align="start">
            <Card padding={6}>
              <form onSubmit={handleCreate}>
                <VStack gap={4}>
                  <Heading level={3}>Add a website</Heading>

                  <TextInput
                    label="Site name"
                    value={name}
                    onChange={setName}
                    placeholder="My portfolio"
                    isRequired
                    width="100%"
                  />

                  <TextInput
                    type="url"
                    label="Website URL"
                    value={url}
                    onChange={setUrl}
                    placeholder="https://example.com"
                    isOptional
                    width="100%"
                  />

                  <TextArea
                    label="Or paste content"
                    value={rawText}
                    onChange={setRawText}
                    placeholder="FAQs, pricing, or docs..."
                    rows={3}
                    isOptional
                    width="100%"
                  />

                  <TextInput
                    label="Greeting"
                    value={greeting}
                    onChange={setGreeting}
                    width="100%"
                  />

                  <VStack gap={2}>
                    <Text type="label">Languages</Text>
                    <HStack gap={1.5} wrap="wrap">
                      {ALL_LANGUAGES.map((l) => {
                        const pressed = langs.includes(l.code);
                        return (
                          <ToggleButton
                            key={l.code}
                            label={l.label}
                            size="sm"
                            isPressed={pressed}
                            onPressedChange={() => toggleLang(l.code)}
                            icon={
                              pressed ? <Icon icon={Check} size="xsm" /> : undefined
                            }
                          >
                            {l.label}
                          </ToggleButton>
                        );
                      })}
                    </HStack>
                  </VStack>

                  <Grid columns={{ minWidth: 150, max: 2 }} gap={3}>
                    <Selector
                      label="Voice"
                      options={VOICE_OPTIONS}
                      value={voice}
                      onChange={(val) => {
                        if (val) setVoice(val);
                      }}
                      width="100%"
                    />
                    <Selector
                      label="Position"
                      options={POSITION_OPTIONS}
                      value={position}
                      onChange={(val) => {
                        if (val) setPosition(val);
                      }}
                      width="100%"
                    />
                  </Grid>

                  <Selector
                    label="Accent color"
                    options={ACCENT_OPTIONS}
                    value={themeColor}
                    onChange={(val) => {
                      if (val) setThemeColor(val);
                    }}
                    width="100%"
                  />

                  {error && <Banner status="error" title={error} />}

                  <Button
                    type="submit"
                    variant="primary"
                    width="100%"
                    isLoading={creating}
                    icon={<Icon icon={Plus} size="sm" />}
                    label="Create widget"
                  />
                </VStack>
              </form>
            </Card>

            <VStack gap={5}>
              <Card padding={6}>
                <VStack gap={3}>
                  <Heading level={3}>Your widgets</Heading>
                  <Divider />
                  {sites.length === 0 ? (
                    <Text color="secondary">
                      No widgets yet. Add your first site to get an embed tag.
                    </Text>
                  ) : (
                    <List hasDividers edge="outset">
                      {sites.map((site) => (
                        <ListItem
                          key={site.id}
                          itemKey={site.id}
                          label={site.name}
                          description={`${site.languages.length} languages`}
                          isSelected={site.id === activeSite?.id}
                          onClick={() => setSelectedId(site.id)}
                          endContent={
                            <HStack gap={1} vAlign="center">
                              <Button
                                label="Preview"
                                size="sm"
                                variant="ghost"
                                href={`/preview/${site.id}`}
                                as={Link}
                                icon={<Icon icon={ExternalLink} size="xsm" />}
                              />
                              <IconButton
                                label={`Delete ${site.name}`}
                                icon={<Icon icon={Trash2} size="sm" />}
                                variant="ghost"
                                size="sm"
                                onClick={() => handleDelete(site.id)}
                              />
                            </HStack>
                          }
                        />
                      ))}
                    </List>
                  )}
                </VStack>
              </Card>

              {activeSite && (
                <Card padding={6}>
                  <VStack gap={3}>
                    <HStack hAlign="between" vAlign="center">
                      <Heading level={3}>Embed code</Heading>
                      <Button
                        label="Open preview"
                        size="sm"
                        variant="secondary"
                        href={`/preview/${activeSite.id}`}
                        as={Link}
                        icon={<Icon icon={ExternalLink} size="xsm" />}
                      />
                    </HStack>
                    <CodeBlock
                      title={activeSite.name}
                      language="html"
                      code={embedSnippet}
                      width="100%"
                      hasCopyButton
                    />
                  </VStack>
                </Card>
              )}
            </VStack>
          </Grid>
        )}
      </VStack>
    </Section>
  );
}
