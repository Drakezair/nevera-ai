import "server-only";
import { DEFAULT_LOCALE, hasLocale, type Locale } from "./config";
import type { Dictionary } from "./dictionaries/es";

const dictionaries: Record<Locale, () => Promise<Dictionary>> = {
  es: () => import("./dictionaries/es").then((m) => m.default),
  en: () => import("./dictionaries/en").then((m) => m.default),
};

export async function getDictionary(locale: string): Promise<Dictionary> {
  return dictionaries[hasLocale(locale) ? locale : DEFAULT_LOCALE]();
}

export function resolveLocale(locale: string): Locale {
  return hasLocale(locale) ? locale : DEFAULT_LOCALE;
}

export type { Dictionary, Locale };
