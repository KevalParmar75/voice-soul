"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { Divider } from "@astryxdesign/core/Divider";
import { Grid } from "@astryxdesign/core/Grid";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { IconButton } from "@astryxdesign/core/IconButton";
import { List, ListItem } from "@astryxdesign/core/List";
import { Section } from "@astryxdesign/core/Section";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import {
  ArrowLeft,
  Check,
  CheckCircle2,
  Copy,
  MessageSquare,
  Mic,
  Shield,
  Zap,
} from "lucide-react";
import { AppFrame } from "@/components/AppFrame";
import { API_URL } from "@/components/AppProvider";

const SAMPLE_PROMPTS = [
  {
    lang: "English",
    text: "What are PayFlow's UPI transaction fees and settlement speeds?",
  },
  {
    lang: "Hindi",
    text: "क्या PayFlow Tally और Zoho Books के साथ GST इनवॉइस एक्सपोर्ट करता है?",
  },
  {
    lang: "Tamil",
    text: "உடனடி செட்டில்மென்ட் கட்டணம் எவ்வளவு?",
  },
  {
    lang: "Telugu",
    text: "PayFlow కస్టమర్ సపోర్ట్ ఏ భాషలలో అందుబాటులో ఉంది?",
  },
];

export default function DemoSitePage() {
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  useEffect(() => {
    const existing = document.getElementById("sarvam-voice-widget-host");
    if (existing) existing.remove();
    (window as unknown as Record<string, unknown>).__SARVAM_VOICE_WIDGET_LOADED__ = false;

    const script = document.createElement("script");
    script.src = "/widget.js";
    script.async = true;
    script.setAttribute("data-site-id", "demo-payflow");
    script.setAttribute("data-api-url", API_URL);
    script.setAttribute("data-langs", "en-IN,hi-IN,ta-IN,te-IN,kn-IN,bn-IN");
    script.setAttribute("data-theme-color", "#ea580c");
    script.setAttribute("data-position", "bottom-right");
    script.setAttribute(
      "data-greeting",
      "Namaste! Ask me anything about PayFlow pricing, UPI settlements, or GST invoicing."
    );
    document.body.appendChild(script);

    return () => {
      script.remove();
      document.getElementById("sarvam-voice-widget-host")?.remove();
      (window as unknown as Record<string, unknown>).__SARVAM_VOICE_WIDGET_LOADED__ = false;
    };
  }, []);

  function copyPrompt(text: string, idx: number) {
    navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1500);
  }

  return (
    <AppFrame variant="surface">
      <Section variant="transparent" paddingBlock={10} paddingInline={6}>
        <VStack
          gap={8}
          maxWidth={1080}
          width="100%"
          style={{ margin: "0 auto", paddingTop: "1.5rem", paddingBottom: "4.5rem" }}
        >
          {/* Top row */}
          <HStack hAlign="between" vAlign="center" wrap="wrap" gap={3}>
            <Button
              label="Back to builder"
              variant="secondary"
              size="sm"
              href="/#builder"
              as={Link}
              icon={<Icon icon={ArrowLeft} size="sm" />}
            />
            <Badge variant="orange" label="Sample website · PayFlow India" />
          </HStack>

          {/* Hero */}
          <VStack gap={4} maxWidth={720}>
            <Heading level={1} type="display-2" textWrap="balance">
              Instant UPI &amp; GST-ready payouts for Indian SMEs.
            </Heading>
            <Text type="large" color="secondary" textWrap="pretty">
              This is a sample site with the voice widget embedded. Tap{" "}
              <strong>Ask with Voice</strong> in the bottom-right corner and
              ask a question in any Indian language.
            </Text>
          </VStack>

          {/* Feature cards */}
          <Grid columns={{ minWidth: 260, max: 3 }} gap={5}>
            <Card variant="muted" padding={6}>
              <VStack gap={3}>
                <Icon icon={Zap} color="accent" size="md" />
                <Heading level={3}>0% UPI fees</Heading>
                <Text type="supporting" color="secondary">
                  Free standard UPI collections up to ₹10 lakh a month, then a
                  flat 0.25% per transaction.
                </Text>
              </VStack>
            </Card>

            <Card variant="muted" padding={6}>
              <VStack gap={3}>
                <Icon icon={CheckCircle2} color="accent" size="md" />
                <Heading level={3}>Instant settlements</Heading>
                <Text type="supporting" color="secondary">
                  T+1 standard payouts, or under 15 seconds 24x7 on the Growth
                  plan for ₹2 per payout.
                </Text>
              </VStack>
            </Card>

            <Card variant="muted" padding={6}>
              <VStack gap={3}>
                <Icon icon={Shield} color="accent" size="md" />
                <Heading level={3}>GST auto-invoicing</Heading>
                <Text type="supporting" color="secondary">
                  Every payment generates a GST invoice with HSN/SAC codes and
                  exports to Tally, Zoho Books, and ClearTax.
                </Text>
              </VStack>
            </Card>
          </Grid>

          {/* Prompts card */}
          <Card padding={6}>
            <VStack gap={4}>
              <HStack hAlign="between" vAlign="center" wrap="wrap" gap={2}>
                <HStack gap={2} vAlign="center">
                  <Icon icon={MessageSquare} color="accent" size="sm" />
                  <Heading level={3}>Try asking</Heading>
                </HStack>
                <HStack gap={1.5} vAlign="center">
                  <Icon icon={Mic} color="secondary" size="xsm" />
                  <Text type="supporting" color="secondary">
                    Speak aloud or copy a prompt into the widget
                  </Text>
                </HStack>
              </HStack>

              <Divider />

              <List hasDividers edge="flush">
                {SAMPLE_PROMPTS.map((item, idx) => (
                  <ListItem
                    key={item.lang}
                    startContent={<Badge variant="neutral" label={item.lang} />}
                    label={item.text}
                    endContent={
                      <IconButton
                        label={`Copy ${item.lang} prompt`}
                        variant="ghost"
                        size="sm"
                        icon={
                          <Icon
                            icon={copiedIdx === idx ? Check : Copy}
                            color={copiedIdx === idx ? "success" : "secondary"}
                            size="sm"
                          />
                        }
                        onClick={() => copyPrompt(item.text, idx)}
                      />
                    }
                  />
                ))}
              </List>
            </VStack>
          </Card>
        </VStack>
      </Section>
    </AppFrame>
  );
}
