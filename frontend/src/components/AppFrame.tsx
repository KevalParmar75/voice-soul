"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AppShell } from "@astryxdesign/core/AppShell";
import { Button } from "@astryxdesign/core/Button";
import { Icon } from "@astryxdesign/core/Icon";
import { IconButton } from "@astryxdesign/core/IconButton";
import { HStack } from "@astryxdesign/core/Stack";
import { Section } from "@astryxdesign/core/Section";
import { Text } from "@astryxdesign/core/Text";
import { TopNav, TopNavHeading, TopNavItem } from "@astryxdesign/core/TopNav";
import { LogOut, Mic, Moon, Sun } from "lucide-react";
import { useApp } from "./AppProvider";
import { AuthDialog } from "./AuthDialog";

export function AppFrame({
  children,
  variant = "surface",
}: {
  children: React.ReactNode;
  variant?: "wash" | "surface" | "section" | "elevated";
}) {
  const pathname = usePathname();
  const {
    user,
    colorMode,
    setColorMode,
    openAuthDialog,
    logout,
  } = useApp();

  const toggleMode = () => {
    setColorMode(colorMode === "dark" ? "light" : "dark");
  };

  return (
    <>
      <AppShell
        height="auto"
        variant={variant}
        contentPadding={0}
        topNav={
          <TopNav
            label="Primary navigation"
            heading={
              <TopNavHeading
                heading="Sarvam Voice"
                headingHref="/"
                logo={<Icon icon={Mic} color="accent" size="md" />}
                as={Link}
              />
            }
            startContent={
              <>
                <TopNavItem
                  label="Builder"
                  href="/#builder"
                  as={Link}
                />
                <TopNavItem
                  label="Guide"
                  href="/#guide"
                  as={Link}
                />
                <TopNavItem
                  label="Live Demo"
                  href="/demo"
                  isSelected={pathname === "/demo"}
                  as={Link}
                />
              </>
            }
            endContent={
              <HStack gap={2} vAlign="center">
                <IconButton
                  label={
                    colorMode === "dark"
                      ? "Switch to light mode"
                      : "Switch to dark mode"
                  }
                  icon={
                    <Icon
                      icon={colorMode === "dark" ? Sun : Moon}
                      size="sm"
                    />
                  }
                  variant="ghost"
                  size="sm"
                  onClick={toggleMode}
                />

                {user ? (
                  <HStack gap={2} vAlign="center">
                    <Text type="supporting" color="secondary">
                      {user.name}
                    </Text>
                    <Button
                      label="Sign out"
                      variant="ghost"
                      size="sm"
                      icon={<Icon icon={LogOut} size="sm" />}
                      onClick={() => logout()}
                    />
                  </HStack>
                ) : (
                  <HStack gap={2} vAlign="center">
                    <Button
                      label="Sign in"
                      variant="ghost"
                      size="sm"
                      onClick={() => openAuthDialog("login")}
                    />
                    <Button
                      label="Get started"
                      variant="primary"
                      size="sm"
                      onClick={() => openAuthDialog("register")}
                    />
                  </HStack>
                )}
              </HStack>
            }
          />
        }
      >
        {children}
      </AppShell>
      <Section variant="transparent" paddingBlock={4} paddingInline={6} dividers={["top"]}>
        <HStack
          hAlign="between"
          vAlign="center"
          wrap="wrap"
          gap={3}
          maxWidth={1080}
          width="100%"
          style={{ margin: "0 auto" }}
        >
          <Text type="supporting" color="secondary">
            Copyright 2026 Sarvam AI. All rights reserved.
          </Text>
          <HStack gap={4} vAlign="center">
            <Link className="site-footer-link" href="/docs">Developer docs</Link>
            <Link className="site-footer-link" href="/demo">Live demo</Link>
          </HStack>
        </HStack>
      </Section>
      <AuthDialog />
    </>
  );
}
