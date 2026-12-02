import type { Ingredient, LLMMetrics, Preferences, RecipesResponse } from "./types";

export function readJSON<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function writeJSON(key: string, value: unknown): boolean {
  if (typeof window === "undefined") return false;
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
}

export interface HistoryEntry {
  id: string;
  at: string;
  thumb?: string;
  ingredients: Ingredient[];
  prefs?: Preferences;
  recipes?: RecipesResponse;
  demo?: boolean;
}

const HISTORY_KEY = "nevera:history:v1";
const METRICS_KEY = "nevera:last-metrics:v1";
const MAX_HISTORY = 8;

export function loadHistory(): HistoryEntry[] {
  const list = readJSON<HistoryEntry[]>(HISTORY_KEY, []);
  return Array.isArray(list) ? list : [];
}

export function saveHistoryEntry(entry: HistoryEntry): HistoryEntry[] {
  const list = [entry, ...loadHistory().filter((e) => e.id !== entry.id)].slice(0, MAX_HISTORY);
  // Trim until it fits the quota.
  for (let n = list.length; n > 0; n--) {
    if (writeJSON(HISTORY_KEY, list.slice(0, n))) return list.slice(0, n);
  }
  return list;
}

export function clearHistory(): void {
  writeJSON(HISTORY_KEY, []);
}

export interface LastMetrics {
  analyze?: LLMMetrics & { timings_ms?: Record<string, number> };
  recipes?: LLMMetrics;
  at?: string;
  demo?: boolean;
}

export function loadLastMetrics(): LastMetrics {
  return readJSON<LastMetrics>(METRICS_KEY, {});
}

export function saveLastMetrics(patch: LastMetrics): void {
  writeJSON(METRICS_KEY, { ...loadLastMetrics(), ...patch, at: new Date().toISOString() });
}
