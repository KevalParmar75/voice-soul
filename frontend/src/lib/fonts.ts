// Google Fonts stylesheet URL loading all 9 Anek script variants + JetBrains Mono.
// Loaded via <link> in layout.tsx rather than next/font/google to avoid Next.js 15's
// build-time regex crash (`loader.js:122`) on certain Google Fonts URLs in Vercel builds.
export const GOOGLE_FONTS_HREF =
  "https://fonts.googleapis.com/css2?" +
  [
    "family=Anek+Latin:wght@400;500;600;700",
    "family=Anek+Devanagari:wght@400;500;600;700",
    "family=Anek+Gujarati:wght@400;500;600;700",
    "family=Anek+Tamil:wght@400;500;600;700",
    "family=Anek+Telugu:wght@400;500;600;700",
    "family=Anek+Kannada:wght@400;500;600;700",
    "family=Anek+Bangla:wght@400;500;600;700",
    "family=Anek+Malayalam:wght@400;500;600;700",
    "family=Anek+Gurmukhi:wght@400;500;600;700",
    "family=JetBrains+Mono:wght@400;500;600",
    "display=swap",
  ].join("&");

export const allFontVariables = "";
