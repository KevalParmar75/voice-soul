"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { Grid } from "@astryxdesign/core/Grid";
import { Heading } from "@astryxdesign/core/Heading";
import { Icon } from "@astryxdesign/core/Icon";
import { Layout, LayoutContent } from "@astryxdesign/core/Layout";
import { List, ListItem } from "@astryxdesign/core/List";
import { Section } from "@astryxdesign/core/Section";
import { HStack, VStack } from "@astryxdesign/core/Stack";
import { Text } from "@astryxdesign/core/Text";
import { ArrowLeft, CheckCircle2, MessageSquare, Shield, Zap } from "lucide-react";
import { AppFrame } from "@/components/AppFrame";
import { API_URL } from "@/components/AppProvider";

export default function DemoSitePage() {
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

  return (
    <AppFrame variant="surface">
      <Section variant="muted" paddingBlock={10} dividers={["bottom"]}>
        <Layout contentWidth={1040} padding={4} height="auto">
          <LayoutContent isScrollable={false} padding={0}>
            <VStack gap={6}>
              <HStack hAlign="between" vAlign="center" wrap="wrap" gap={3}>
                <Badge variant="orange" label="Live Demo · PayFlow India" />
                <Button
                  label="Back to Builder"
                  variant="secondary"
                  size="sm"
                  href="/"
                  as={Link}
                  icon={<Icon icon={ArrowLeft} size="sm" />}
                />
              </HStack>

              <VStack gap={3} maxWidth={720}>
                <Heading level={1} type="display-2">
                  Instant UPI & GST-ready payouts for Indian SMEs.
                </Heading>
                <Text type="large" color="secondary">
                  Click the floating <strong>Ask with Voice</strong> button in the
                  bottom-right corner to try it in English, Hindi, or Tamil.
                </Text>
              </VStack>

              <Grid columns={{ minWidth: 240, max: 3 }} gap={4}>
                <Card padding={5}>
                  <VStack gap={2}>
                    <Icon icon={Zap} color="accent" size="md" />
                    <Heading level={3}>0% UPI Fees</Heading>
                    <Text type="supporting" color="secondary">
                      Free standard UPI collections up to ₹10 lakh/month, then 0.25% flat.
                    </Text>
                  </VStack>
                </Card>

                <Card padding={5}>
                  <VStack gap={2}>
                    <Icon icon={CheckCircle2} color="accent" size="md" />
                    <Heading level={3}>Instant Settlements</Heading>
                    <Text type="supporting" color="secondary">
                      T+1 standard or under 15 seconds 24x7 on the Growth plan for ₹2 per payout.
                    </Text>
                  </VStack>
                </Card>

                <Card padding={5}>
                  <VStack gap={2}>
                    <Icon icon={Shield} color="accent" size="md" />
                    <Heading level={3}>GST Auto-Invoicing</Heading>
                    <Text type="supporting" color="secondary">
                      Export directly to Tally, Zoho Books, and ClearTax with HSN/SAC codes.
                    </Text>
                  </VStack>
                </Card>
              </Grid>

              <Card padding={5}>
                <VStack gap={3}>
                  <HStack gap={2} vAlign="center">
                    <Icon icon={MessageSquare} color="accent" size="sm" />
                    <Heading level={3}>Try asking these questions</Heading>
                  </HStack>
                  <List hasDividers density="compact" edge="flush">
                    <ListItem
                      label="English"
                      description="What are PayFlow's UPI transaction fees and settlement speeds?"
                    />
                    <ListItem
                      label="Hindi (हिन्दी)"
                      description="क्या PayFlow Tally और Zoho Books के साथ GST इनवॉइस एक्सपोर्ट करता है?"
                    />
                    <ListItem
                      label="Tamil (தமிழ்)"
                      description="உடனடி செட்டில்மென்ட் கட்டணம் எவ்வளவு?"
                    />
                  </List>
                </VStack>
              </Card>
            </VStack>
          </LayoutContent>
        </Layout>
      </Section>
    </AppFrame>
  );
}
