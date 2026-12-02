"use client";

import { createContext, useContext, useMemo } from "react";
import { DEFAULT_LOCALE, LOCALE_TAGS, type Locale } from "./config";
import type { Dictionary } from "./dictionaries/es";

interface I18nValue {
  lang: Locale;
  /** BCP 47 tag for Intl. */
  tag: string;
  t: Dictionary;
  /** Prefix an internal path with the current locale. */
  href: (path: string) => string;
}

const Ctx = createContext<I18nValue | null>(null);

export function I18nProvider({ lang, dict, children }: { lang: Locale; dict: Dictionary; children: React.ReactNode }) {
  const value = useMemo<I18nValue>(
    () => ({
      lang,
      tag: LOCALE_TAGS[lang] ?? LOCALE_TAGS[DEFAULT_LOCALE],
      t: dict,
      href: (path: string) => `/${lang}${path === "/" ? "" : path}`,
    }),
    [lang, dict],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n(): I18nValue {
  const v = useContext(Ctx);
  if (!v) throw new Error("useI18n must be used inside <I18nProvider>");
  return v;
}
