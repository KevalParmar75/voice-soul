"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export function LegacyHashRedirect() {
  const router = useRouter();
  useEffect(() => {
    const hash = window.location.hash;
    if (hash === "#builder") {
      router.replace("/builder");
    } else if (hash === "#guide") {
      router.replace("/docs");
    }
  }, [router]);
  return null;
}
