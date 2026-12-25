"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Badge } from "@astryxdesign/core/Badge";
import { Banner } from "@astryxdesign/core/Banner";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import { Divider } from "@astryxdesign/core/Divider";
import { Grid } from "@astryxdesign/core/Grid";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { List, ListItem } from "@astryxdesign/core/List";
import { Section } from "@astryxdesign/core/Section";
import { Spinner } from "@astryxdesign/core/Spinner";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Tab, TabList } from "@astryxdesign/core/TabList";
import { Text } from "@astryxdesign/core/Text";
import { TextInput } from "@astryxdesign/core/TextInput";
import {
  ArrowLeft,
  ExternalLink,
  Globe,
  Lock,
  MessageSquare,
  Search,
} from "lucide-react";
import { AppFrame } from "@/components/AppFrame";
import { API_URL, useApp } from "@/components/AppProvider";
import type { SiteRecord, SiteSection } from "@/components/WidgetBuilder";

const LANG_NAMES: Record<string, string> = {
  "en-IN": "English",
  "hi-IN": "Hindi",
  "ta-IN": "Tamil",
  "te-IN": "Telugu",
  "kn-IN": "Kannada",
  "bn-IN": "Bengali",
  "ml-IN": "Malayalam",
  "mr-IN": "Marathi",
  "gu-IN": "Gujarati",
  "pa-IN": "Punjabi",
};

export default function PreviewSitePage() {
  const params = useParams<{ siteId: string }>();
  const siteId = params?.siteId;
  const { user, isLoading: authLoading, authFetch, openAuthDialog } = useApp();

  const [site, setSite] = useState<SiteRecord | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState("sections");
  const [query, setQuery] = useState("");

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
    script.setAttribute("data-greeting", site.greeting || "Hi! Ask me anything.");
    document.body.appendChild(script);

    return () => {
      script.remove();
      document.getElementById("sarvam-voice-widget-host")?.remove();
      (window as unknown as Record<string, unknown>).__SARVAM_VOICE_WIDGET_LOADED__ = false;
    };
  }, [site]);

  const sections: SiteSection[] = useMemo(() => {
    if (!site) return [];
    if (site.sections && site.sections.length > 0) return site.sections;
    return (site.chunks || []).map((c) => ({
      id: c.id,
      title: c.title,
      url: c.url,
      summary: c.text,
      category: "page",
    }));
  }, [site]);

  const filteredSections = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return sections;
    return sections.filter((s) =>
      `${s.title} ${s.category || ""} ${s.summary || ""} ${s.text || ""} ${(s.facts || []).join(" ")} ${(s.keywords || []).join(" ")}`
        .toLowerCase()
        .includes(q)
    );
  }, [sections, query]);

  const origin =
    typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";

  const embedCode = site
    ? `<script\n  src="${origin}/widget.js"\n  data-site-id="${site.id}"\n  data-api-url="${API_URL}"\n  data-langs="${site.languages.join(",")}"\n  data-theme-color="${site.theme_color}"\n  data-position="${site.position}"\n  data-greeting="${site.greeting}"\n  async\n></script>`
    : "";

  const jsonPreview = site
    ? JSON.stringify(
        {
          id: site.id,
          name: site.name,
          url: site.url,
          meta: site.meta,
          keyterms: site.keyterms,
          contact: site.contact,
          pages: site.pages || sections,
          faqs: site.faqs || [],
        },
        null,
        2
      )
    : "";

  const pageUrls = site?.meta?.page_urls?.length
    ? site.meta.page_urls
    : Array.from(new Set(sections.map((s) => s.url).filter(Boolean) as string[]));

  const faqs = site?.faqs || [];
  const pagesCount = site?.meta?.pages_crawled || pageUrls.length || 1;

  return (
    <AppFrame variant="surface">
      <Section variant="transparent" paddingBlock={10} paddingInline={6}>
        <VStack
          gap={6}
          maxWidth={1080}
          width="100%"
          style={{ margin: "0 auto", paddingTop: "1.5rem", paddingBottom: "4rem" }}
        >
          {/* Top action bar */}
          <HStack hAlign="between" vAlign="center" wrap="wrap" gap={3}>
            <Button
              label="Back to builder"
              variant="secondary"
              size="sm"
              href="/#builder"
              as={Link}
              icon={<Icon icon={ArrowLeft} size="sm" />}
            />
            {site && (
              <HStack gap={2} vAlign="center" wrap="wrap">
                <Badge variant="success" label="Live preview active" />
                {site.url && (
                  <Button
                    label="Open site"
                    variant="ghost"
                    size="sm"
                    href={site.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    icon={<Icon icon={ExternalLink} size="sm" />}
                  />
                )}
              </HStack>
            )}
          </HStack>

          {loading || authLoading ? (
            <Card padding={8}>
              <HStack hAlign="center">
                <Spinner size="md" label="Loading preview..." />
              </HStack>
            </Card>
          ) : !user ? (
            <Card padding={8}>
              <VStack gap={4} hAlign="center" maxWidth={440} style={{ margin: "0 auto" }}>
                <Icon icon={Lock} color="accent" size="lg" />
                <Heading level={2} justify="center">
                  Sign in to view this preview
                </Heading>
                <Text color="secondary" justify="center">
                  This widget belongs to a private account. Sign in to test and
                  inspect it.
                </Text>
                <Button
                  label="Sign in"
                  variant="primary"
                  onClick={() => openAuthDialog("login")}
                />
              </VStack>
            </Card>
          ) : error ? (
            <Banner status="error" title={error} />
          ) : site ? (
            <>
              {/* Hero header card */}
              <VStack gap={3}>
                <HStack gap={2} vAlign="center" wrap="wrap">
                  {site.languages.map((code) => (
                    <Badge
                      key={code}
                      variant="neutral"
                      label={LANG_NAMES[code] || code}
                    />
                  ))}
                  {site.meta?.sitemap_found && (
                    <Badge variant="orange" label="Sitemap indexed" />
                  )}
                </HStack>

                <Heading level={1} type="display-2">
                  {site.name}
                </Heading>

                <VStack maxWidth={720}>
                  <Text type="large" color="secondary">
                    {site.meta?.tagline ||
                      site.description ||
                      "Click the floating voice button in the corner to test answers live."}
                  </Text>
                </VStack>

                {site.url && (
                  <HStack gap={1.5} vAlign="center">
                    <Icon icon={Globe} size="xsm" color="secondary" />
                    <Text type="supporting" color="secondary">
                      {site.url}
                    </Text>
                  </HStack>
                )}
              </VStack>

              {/* Compact metric row */}
              <Grid columns={{ minWidth: 160, max: 4 }} gap={4}>
                <Card variant="muted" padding={4}>
                  <VStack gap={1}>
                    <Text type="supporting" color="secondary">
                      Pages crawled
                    </Text>
                    <Heading level={2}>{pagesCount}</Heading>
                  </VStack>
                </Card>
                <Card variant="muted" padding={4}>
                  <VStack gap={1}>
                    <Text type="supporting" color="secondary">
                      Sections
                    </Text>
                    <Heading level={2}>{sections.length}</Heading>
                  </VStack>
                </Card>
                <Card variant="muted" padding={4}>
                  <VStack gap={1}>
                    <Text type="supporting" color="secondary">
                      FAQs
                    </Text>
                    <Heading level={2}>{faqs.length}</Heading>
                  </VStack>
                </Card>
                <Card variant="muted" padding={4}>
                  <VStack gap={1}>
                    <Text type="supporting" color="secondary">
                      Languages
                    </Text>
                    <Heading level={2}>{site.languages.length}</Heading>
                  </VStack>
                </Card>
              </Grid>

              {/* Tabbed workspace */}
              <Card padding={6}>
                <VStack gap={5}>
                  <TabList value={tab} onChange={setTab} hasDivider edge="outset">
                    <Tab value="sections" label={`Content (${sections.length})`} />
                    <Tab value="faqs" label={`FAQs (${faqs.length})`} />
                    <Tab value="pages" label={`Pages (${pageUrls.length})`} />
                    <Tab value="embed" label="Embed & JSON" />
                  </TabList>

                  {tab === "sections" && (
                    <VStack gap={4}>
                      <TextInput
                        label="Filter indexed content"
                        isLabelHidden
                        value={query}
                        onChange={setQuery}
                        placeholder="Search titles, summaries, or keywords..."
                        startIcon={<Icon icon={Search} size="sm" />}
                        hasClear
                        width="100%"
                      />

                      {filteredSections.length === 0 ? (
                        <Text color="secondary">No matching sections found.</Text>
                      ) : (
                        <Grid columns={{ minWidth: 280, max: 2 }} gap={4}>
                          {filteredSections.map((sec) => (
                            <Card key={sec.id} variant="muted" padding={5}>
                              <VStack gap={2}>
                                <HStack hAlign="between" vAlign="center" gap={2}>
                                  <Heading level={4}>{sec.title}</Heading>
                                  {sec.category && (
                                    <Badge
                                      variant="neutral"
                                      label={sec.category}
                                    />
                                  )}
                                </HStack>

                                <Text type="supporting" color="secondary">
                                  {sec.summary || sec.text}
                                </Text>

                                {sec.facts && sec.facts.length > 0 && (
                                  <>
                                    <Divider />
                                    <VStack gap={1}>
                                      {sec.facts.slice(0, 4).map((fact, idx) => (
                                        <Text
                                          key={idx}
                                          type="supporting"
                                          color="primary"
                                        >
                                          • {fact}
                                        </Text>
                                      ))}
                                    </VStack>
                                  </>
                                )}
                              </VStack>
                            </Card>
                          ))}
                        </Grid>
                      )}
                    </VStack>
                  )}

                  {tab === "faqs" && (
                    <VStack gap={4}>
                      {faqs.length === 0 ? (
                        <Text color="secondary">
                          No FAQs generated for this site yet.
                        </Text>
                      ) : (
                        <List hasDividers edge="flush">
                          {faqs.map((faq, i) => (
                            <ListItem
                              key={i}
                              startContent={
                                <Icon icon={MessageSquare} color="accent" size="sm" />
                              }
                              label={faq.q}
                              description={
                                <Text type="supporting" color="secondary">
                                  {faq.a}
                                </Text>
                              }
                            />
                          ))}
                        </List>
                      )}

                      {site.keyterms && site.keyterms.length > 0 && (
                        <>
                          <Divider />
                          <VStack gap={2}>
                            <Text type="label" color="secondary">
                              Extracted keyterms
                            </Text>
                            <HStack gap={1.5} wrap="wrap">
                              {site.keyterms.map((k) => (
                                <Badge key={k} variant="neutral" label={k} />
                              ))}
                            </HStack>
                          </VStack>
                        </>
                      )}
                    </VStack>
                  )}

                  {tab === "pages" && (
                    <VStack gap={3}>
                      {pageUrls.length === 0 ? (
                        <Text color="secondary">No page URLs recorded.</Text>
                      ) : (
                        <List hasDividers density="compact" edge="flush">
                          {pageUrls.map((u) => (
                            <ListItem
                              key={u}
                              startContent={<Icon icon={Globe} size="sm" color="secondary" />}
                              label={u}
                              href={u}
                              target="_blank"
                              rel="noopener noreferrer"
                              endContent={<Icon icon={ExternalLink} size="xsm" color="secondary" />}
                            />
                          ))}
                        </List>
                      )}
                    </VStack>
                  )}

                  {tab === "embed" && (
                    <VStack gap={5}>
                      <VStack gap={2}>
                        <Heading level={4}>Embed snippet</Heading>
                        <CodeBlock
                          title="Paste before </body>"
                          language="html"
                          code={embedCode}
                          width="100%"
                          hasCopyButton
                        />
                      </VStack>

                      <VStack gap={2}>
                        <Heading level={4}>Structured JSON</Heading>
                        <CodeBlock
                          title={`${site.id}.json`}
                          language="json"
                          code={jsonPreview}
                          width="100%"
                          maxHeight={420}
                          hasCopyButton
                        />
                      </VStack>
                    </VStack>
                  )}
                </VStack>
              </Card>
            </>
          ) : null}
        </VStack>
      </Section>
    </AppFrame>
  );
}
