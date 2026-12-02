"use client";

import { History, Trash2 } from "lucide-react";
import { useI18n } from "@/i18n/client";
import { fmt } from "@/i18n/config";
import type { HistoryEntry } from "@/lib/storage";

function relative(iso: string, tag: string, justNow: string) {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  const rtf = new Intl.RelativeTimeFormat(tag, { numeric: "auto" });
  if (diff < 60) return justNow;
  if (diff < 3600) return rtf.format(-Math.round(diff / 60), "minute");
  if (diff < 86400) return rtf.format(-Math.round(diff / 3600), "hour");
  return rtf.format(-Math.round(diff / 86400), "day");
}

export function HistoryPanel({
  entries,
  onOpen,
  onClear,
}: {
  entries: HistoryEntry[];
  onOpen: (e: HistoryEntry) => void;
  onClear: () => void;
}) {
  const { t, tag } = useI18n();
  const h = t.app.history;
  if (!entries.length) return null;
  return (
    <section aria-labelledby="history-title" className="rounded-[var(--radius-lg)] border border-line bg-bg-subtle p-5">
      <div className="flex items-center justify-between">
        <h2 id="history-title" className="inline-flex items-center gap-2 font-sans text-base font-semibold tracking-normal">
          <History className="size-4 text-muted" aria-hidden /> {h.title}
        </h2>
        <button type="button" onClick={onClear} className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold text-muted hover:bg-surface-2 hover:text-ink">
          <Trash2 className="size-3.5" aria-hidden /> {h.clear}
        </button>
      </div>
      <p className="mt-1 text-xs text-muted">{h.note}</p>
      <ul className="mt-4 flex gap-3 overflow-x-auto pb-1">
        {entries.map((e) => (
          <li key={e.id} className="shrink-0">
            <button
              type="button"
              onClick={() => onOpen(e)}
              className="group flex w-44 flex-col overflow-hidden rounded-2xl border border-line bg-surface text-left shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-md"
            >
              <span className="relative block h-24 bg-surface-2">
                {e.thumb ? (
                  // eslint-disable-next-line @next/next/no-img-element -- local data URL
                  <img src={e.thumb} alt="" className="h-full w-full object-cover" />
                ) : (
                  <span className="grid h-full place-items-center font-display text-3xl text-line-strong">{e.demo ? h.demo.toLowerCase() : "✎"}</span>
                )}
                {e.demo && <span className="absolute left-2 top-2 rounded-full bg-ink/80 px-2 py-0.5 text-[0.65rem] font-semibold text-bg">{h.demo}</span>}
              </span>
              <span className="p-3">
                <span className="block truncate text-sm font-semibold">{e.ingredients.slice(0, 3).map((i) => i.name).join(", ")}</span>
                <span className="mt-0.5 block text-xs text-muted">
                  {fmt(h.ingredients, { n: e.ingredients.length })} · {relative(e.at, tag, h.justNow)}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
