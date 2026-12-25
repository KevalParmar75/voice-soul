"use client";

import React, { useState } from "react";
import { Card } from "@astryxdesign/core/Card";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import { Grid } from "@astryxdesign/core/Grid";
import { Heading } from "@astryxdesign/core/Heading";
import { Section } from "@astryxdesign/core/Section";
import { VStack } from "@astryxdesign/core/Stack";
import { Tab, TabList } from "@astryxdesign/core/TabList";
import { Text } from "@astryxdesign/core/Text";

const SNIPPETS: Record<string, { title: string; lang: string; code: string }> = {
  html: {
    title: "index.html",
    lang: "html",
    code: `<script
  src="https://your-site/widget.js"
  data-site-id="YOUR_ID"
  data-langs="en-IN,hi-IN,ta-IN"
  async
></script>`,
  },
  nextjs: {
    title: "app/layout.tsx",
    lang: "tsx",
    code: `import Script from "next/script";

<Script
  src="https://your-site/widget.js"
  data-site-id="YOUR_ID"
  data-langs="en-IN,hi-IN,ta-IN"
  strategy="afterInteractive"
/>`,
  },
  react: {
    title: "index.html",
    lang: "html",
    code: `<script
  src="https://your-site/widget.js"
  data-site-id="YOUR_ID"
  data-langs="en-IN,hi-IN"
  async
></script>`,
  },
};

export function GettingStartedSection() {
  const [tab, setTab] = useState("html");
  const active = SNIPPETS[tab];

  return (
    <Section variant="transparent" paddingBlock={10} paddingInline={6}>
      <VStack
        gap={6}
        maxWidth={1080}
        width="100%"
        id="guide"
        style={{ margin: "0 auto", paddingTop: "2rem", paddingBottom: "2.5rem" }}
      >
        <VStack gap={1.5}>
          <Heading level={2}>Add it in seconds</Heading>
          <Text color="secondary">
            Three steps from URL to a live multilingual voice button.
          </Text>
        </VStack>

        <Grid columns={{ minWidth: 240, max: 3 }} gap={5}>
          <Card variant="muted" padding={5}>
            <VStack gap={2}>
              <Text type="label" color="accent">01</Text>
              <Heading level={3}>Add your site</Heading>
              <Text color="secondary">
                Paste your URL or docs text and choose the languages you want to support.
              </Text>
            </VStack>
          </Card>

          <Card variant="muted" padding={5}>
            <VStack gap={2}>
              <Text type="label" color="accent">02</Text>
              <Heading level={3}>Paste one tag</Heading>
              <Text color="secondary">
                Drop the generated script tag before &lt;/body&gt; — isolated styles won&apos;t touch your site.
              </Text>
            </VStack>
          </Card>

          <Card variant="muted" padding={5}>
            <VStack gap={2}>
              <Text type="label" color="accent">03</Text>
              <Heading level={3}>Go live</Heading>
              <Text color="secondary">
                Visitors tap the mic, speak naturally, and hear instant spoken answers.
              </Text>
            </VStack>
          </Card>
        </Grid>

        <Card padding={6}>
          <VStack gap={4}>
            <TabList value={tab} onChange={setTab} hasDivider edge="outset">
              <Tab value="html" label="HTML" />
              <Tab value="nextjs" label="Next.js" />
              <Tab value="react" label="React / Vite" />
            </TabList>
            <CodeBlock
              title={active.title}
              language={active.lang}
              code={active.code}
              width="100%"
              hasCopyButton
            />
          </VStack>
        </Card>
      </VStack>
    </Section>
  );
}
