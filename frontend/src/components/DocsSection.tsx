"use client";

import { Card } from "@astryxdesign/core/Card";
import { Divider } from "@astryxdesign/core/Divider";
import { Grid } from "@astryxdesign/core/Grid";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { List, ListItem } from "@astryxdesign/core/List";
import { Section } from "@astryxdesign/core/Section";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import { Code, Server } from "lucide-react";

const ATTRIBUTES = [
  { name: "data-site-id", desc: "Required. Unique widget ID generated in your private dashboard." },
  { name: "data-api-url", desc: "Base URL of your FastAPI server (defaults to http://localhost:8000)." },
  { name: "data-langs", desc: "Comma-separated BCP-47 codes, e.g. en-IN,hi-IN,ta-IN,te-IN." },
  { name: "data-theme-color", desc: "Hex accent color used for the floating mic button and active chips." },
  { name: "data-position", desc: "Floating position on screen: bottom-right or bottom-left." },
  { name: "data-greeting", desc: "Initial welcome message shown when a visitor opens the widget." },
];

const ENDPOINTS = [
  { name: "POST /api/auth/register", desc: "Create a private account (scrypt password hashing)." },
  { name: "POST /api/auth/login", desc: "Verify credentials and issue a Bearer session token." },
  { name: "GET /api/sites", desc: "Auth required. Lists ONLY widgets owned by the signed-in user." },
  { name: "POST /api/sites", desc: "Auth required. Scrapes URL or chunks pasted text into your workspace." },
  { name: "DELETE /api/sites/:id", desc: "Auth required. Enforces owner check before deleting." },
  { name: "POST /api/voice-ask", desc: "Public runtime for widget.js: Saaras v4 -> Sarvam 105B -> Bulbul v4-flash." },
];

export function DocsSection() {
  return (
    <Section variant="muted" paddingBlock={10} paddingInline={6}>
      <VStack gap={6} id="docs" maxWidth={1080} width="100%" style={{ margin: "0 auto" }}>
        <VStack gap={1}>
          <Heading level={2}>Developer reference</Heading>
          <Text color="secondary">
            Embed settings and API endpoints for the voice widget.
          </Text>
        </VStack>

        <Grid columns={{ minWidth: 320, max: 2 }} gap={5}>
          <Card padding={5}>
            <VStack gap={3}>
              <HStack gap={2} vAlign="center">
                <Icon icon={Code} color="accent" size="sm" />
                <Heading level={3}>Script tag attributes</Heading>
              </HStack>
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

          <Card padding={5}>
            <VStack gap={3}>
              <HStack gap={2} vAlign="center">
                <Icon icon={Server} color="accent" size="sm" />
                <Heading level={3}>API endpoints</Heading>
              </HStack>
              <Divider />
              <List hasDividers density="compact" edge="flush">
                {ENDPOINTS.map((ep) => (
                  <ListItem
                    key={ep.name}
                    label={<Text type="code" weight="semibold">{ep.name}</Text>}
                    description={ep.desc}
                  />
                ))}
              </List>
            </VStack>
          </Card>
        </Grid>
      </VStack>
    </Section>
  );
}
