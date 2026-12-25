"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import { Divider } from "@astryxdesign/core/Divider";
import { Heading } from "@astryxdesign/core/Heading";
import { List, ListItem } from "@astryxdesign/core/List";
import { Section } from "@astryxdesign/core/Section";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Tab, TabList } from "@astryxdesign/core/TabList";
import { Text } from "@astryxdesign/core/Text";
import { API_URL } from "./AppProvider";

const INSTALL_SNIPPETS: Record<string, { title: string; lang: string; code: string }> = {
  html: {
    title: "index.html",
    lang: "html",
    code: `<!-- Place right before </body> on any webpage -->
<script
  src="https://your-widget-host/widget.js"
  data-site-id="YOUR_SITE_ID"
  data-api-url="${API_URL}"
  data-langs="en-IN,hi-IN,ta-IN,te-IN"
  data-theme-color="#FF8A2A"
  data-position="bottom-right"
  data-greeting="Hi! Ask me anything about this website."
  async
></script>`,
  },
  nextjs: {
    title: "app/layout.tsx",
    lang: "tsx",
    code: `import Script from "next/script";

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        {children}
        <Script
          src="https://your-widget-host/widget.js"
          data-site-id="YOUR_SITE_ID"
          data-api-url="${API_URL}"
          data-langs="en-IN,hi-IN,ta-IN"
          data-theme-color="#FF8A2A"
          strategy="afterInteractive"
        />
      </body>
    </html>
  );
}`,
  },
  react: {
    title: "index.html (React / Vite)",
    lang: "html",
    code: `<!doctype html>
<html lang="en">
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
    <script
      src="https://your-widget-host/widget.js"
      data-site-id="YOUR_SITE_ID"
      data-api-url="${API_URL}"
      data-langs="en-IN,hi-IN,gu-IN"
      data-theme-color="#FF8A2A"
      async
    ></script>
  </body>
</html>`,
  },
};

const ATTRIBUTES = [
  { name: "data-site-id", desc: "Required. Unique widget ID created in the builder." },
  { name: "data-api-url", desc: "Base URL of the voice API." },
  { name: "data-langs", desc: "Comma-separated BCP-47 language codes (e.g. en-IN,hi-IN,gu-IN)." },
  { name: "data-theme-color", desc: "Hex accent color used for the floating button." },
  { name: "data-position", desc: "Corner placement: bottom-right or bottom-left." },
  { name: "data-greeting", desc: "Opening message shown when visitors open the widget." },
];

export function DocsGuide() {
  const [tab, setTab] = useState("html");
  const active = INSTALL_SNIPPETS[tab];

  return (
    <Section variant="transparent" paddingBlock={10} paddingInline={6}>
      <VStack
        gap={8}
        maxWidth={960}
        width="100%"
        style={{ margin: "0 auto", paddingTop: "1.5rem", paddingBottom: "3.5rem" }}
      >
        <VStack gap={2}>
          <Heading level={1} type="display-2">
            Install guide
          </Heading>
          <Text type="large" color="secondary">
            Add the voice widget to any website with a single script tag.
          </Text>
        </VStack>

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

            <HStack gap={3} wrap="wrap">
              <Button
                label="Open builder"
                variant="primary"
                href="/builder"
                as={Link}
              />
              <Button
                label="Try live demo"
                variant="secondary"
                href="/demo"
                as={Link}
              />
            </HStack>
          </VStack>
        </Card>

        <Card padding={6}>
          <VStack gap={3}>
            <Heading level={2}>Script tag options</Heading>
            <Divider />
            <List hasDividers density="compact" edge="flush">
              {ATTRIBUTES.map((attr) => (
                <ListItem
                  key={attr.name}
                  label={<Text type="code" weight="semibold">{attr.name}</Text>}
                  description={attr.desc}
                />
              ))}
            </List>
          </VStack>
        </Card>
      </VStack>
    </Section>
  );
}
