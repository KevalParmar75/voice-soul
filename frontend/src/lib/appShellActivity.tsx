"use client";

import React from "react";

/**
 * Next.js 15 bundles an internal React build without React.Activity while still
 * running React 19 at the app root. This lightweight shim keeps AppShell's
 * fallback behavior identical without triggering webpack's static export error.
 */
export const HasActivity = false;

export function ActivityWrapper({
  children,
}: {
  mode: "visible" | "hidden";
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
