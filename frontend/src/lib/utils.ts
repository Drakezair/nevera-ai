import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatMs(ms?: number | null): string {
  if (ms == null) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(ms < 10_000 ? 1 : 0)} s`;
}

export function capitalize(s: string, locale = "es"): string {
  return s.charAt(0).toLocaleUpperCase(locale) + s.slice(1);
}

export const SITE = {
  name: "Nevera AI",
  repo: process.env.NEXT_PUBLIC_REPO_URL || "https://github.com/Drakezair/nevera-ai",
  url: process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000",
};
