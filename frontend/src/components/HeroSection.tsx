"use client";

import React from "react";
import Link from "next/link";
import { Button } from "@astryxdesign/core/Button";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { Section } from "@astryxdesign/core/Section";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import { ArrowRight, Headphones } from "lucide-react";
import { useApp } from "./AppProvider";

const SNIPPET = `<script src="https://your-site/widget.js" data-site-id="YOUR_ID" async></script>`;

export function HeroSection() {
  const { user, openAuthDialog } = useApp();

  return (
    <Section variant="transparent" paddingBlock={10} paddingInline={6}>
      <VStack
        gap={6}
        hAlign="center"
        maxWidth={760}
        width="100%"
        style={{ margin: "0 auto", paddingTop: "5rem", paddingBottom: "4.5rem" }}
      >
        <Heading level={1} type="display-1" justify="center" textWrap="balance" className="home-hero-title">
          Let your website speak for itself.
        </Heading>

        <Text type="large" color="secondary" justify="center" textWrap="pretty">
          Give visitors a natural way to ask questions and hear answers—in the
          languages they use every day.
        </Text>

        <HStack gap={3} wrap="wrap" hAlign="center">
          {user ? (
            <Button
              label="Create a widget"
              variant="primary"
              size="lg"
              href="#builder"
              endContent={<Icon icon={ArrowRight} size="sm" />}
            />
          ) : (
            <Button
              label="Build your voice widget"
              variant="primary"
              size="lg"
              onClick={() => openAuthDialog("register")}
              endContent={<Icon icon={ArrowRight} size="sm" />}
            />
          )}
          <Button
            label="Try live demo"
            variant="secondary"
            size="lg"
            href="/demo"
            as={Link}
            icon={<Icon icon={Headphones} size="sm" />}
          />
        </HStack>

        <VStack width="100%" maxWidth={680} style={{ paddingTop: "1rem" }}>
          <CodeBlock
            language="html"
            code={SNIPPET}
            width="100%"
            hasCopyButton
            hasLanguageLabel={false}
          />
        </VStack>
      </VStack>
    </Section>
  );
}
