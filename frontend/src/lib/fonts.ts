import {
  Anek_Bangla,
  Anek_Devanagari,
  Anek_Gujarati,
  Anek_Gurmukhi,
  Anek_Kannada,
  Anek_Latin,
  Anek_Malayalam,
  Anek_Tamil,
  Anek_Telugu,
  JetBrains_Mono,
} from "next/font/google";

export const anekLatin = Anek_Latin({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-latin",
  display: "swap",
});

export const anekDevanagari = Anek_Devanagari({
  subsets: ["devanagari"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-devanagari",
  display: "swap",
});

export const anekGujarati = Anek_Gujarati({
  subsets: ["gujarati"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-gujarati",
  display: "swap",
});

export const anekTamil = Anek_Tamil({
  subsets: ["tamil"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-tamil",
  display: "swap",
});

export const anekTelugu = Anek_Telugu({
  subsets: ["telugu"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-telugu",
  display: "swap",
});

export const anekKannada = Anek_Kannada({
  subsets: ["kannada"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-kannada",
  display: "swap",
});

export const anekBangla = Anek_Bangla({
  subsets: ["bengali"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-bangla",
  display: "swap",
});

export const anekMalayalam = Anek_Malayalam({
  subsets: ["malayalam"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-malayalam",
  display: "swap",
});

export const anekGurmukhi = Anek_Gurmukhi({
  subsets: ["gurmukhi"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-anek-gurmukhi",
  display: "swap",
});

export const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-mono",
  display: "swap",
});

export const allFontVariables = [
  anekLatin.variable,
  anekDevanagari.variable,
  anekGujarati.variable,
  anekTamil.variable,
  anekTelugu.variable,
  anekKannada.variable,
  anekBangla.variable,
  anekMalayalam.variable,
  anekGurmukhi.variable,
  jetbrainsMono.variable,
].join(" ");
