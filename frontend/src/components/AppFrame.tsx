"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AppShell } from "@astryxdesign/core/AppShell";
import { Button } from "@astryxdesign/core/Button";
import { Icon } from "@astryxdesign/core/Icon";
import { IconButton } from "@astryxdesign/core/IconButton";
import { HStack } from "@astryxdesign/core/Stack";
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
                heading="Voice Soul"
                headingHref="/"
                logo={<Icon icon={Mic} color="accent" size="md" />}
                as={Link}
              />
            }
            startContent={
              <>
                <TopNavItem
                  label="Builder"
                  href="/builder"
                  isSelected={pathname === "/builder"}
                  as={Link}
                />
                <TopNavItem
                  label="Docs"
                  href="/docs"
                  isSelected={pathname === "/docs"}
                  as={Link}
                />
                <TopNavItem
                  label="Live Demo"
                  href="/demo"
                  isSelected={pathname === "/demo"}
                  as={Link}
                />
                <TopNavItem
                  label="Lab"
                  href="/lab"
                  isSelected={pathname === "/lab"}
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
                      label="Create a widget"
                      variant="primary"
                      size="sm"
                      href="/builder"
                      as={Link}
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

      <footer className="svw-footer">
        <div className="svw-footer-inner">
          <div className="svw-footer-meta">
            <p className="svw-footer-copy">
              © 2026 Keval Parmar. All rights reserved.
            </p>
            <p className="svw-footer-sub">Built with Sarvam AI</p>
          </div>
          <nav className="svw-footer-links" aria-label="Footer">
            <Link className="svw-footer-link" href="/docs">
              Developer docs
            </Link>
            <Link className="svw-footer-link" href="/demo">
              Live demo
            </Link>
          </nav>
        </div>
      </footer>

      <AuthDialog />
    </>
  );
}
