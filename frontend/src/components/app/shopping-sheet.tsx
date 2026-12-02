"use client";

import { Check, Copy, Share2 } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import type { ShoppingItem } from "@/lib/types";
import { useI18n } from "@/i18n/client";
import { fmt, plural } from "@/i18n/config";
import { capitalize, cn } from "@/lib/utils";

export function ShoppingSheet({
  open,
  onOpenChange,
  items,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  items: ShoppingItem[];
}) {
  const { t, tag } = useI18n();
  const s = t.app.shopping;
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const pending = items.filter((i) => !checked[i.name]);
  const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";

  const text = useMemo(
    () => [s.shareHeader, "", ...pending.map((i) => `• ${capitalize(i.name, tag)}`)].join("\n"),
    [pending, s.shareHeader, tag],
  );

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success(s.copied, { description: fmt(s.copiedDesc, { n: pending.length, items: plural(pending.length, s.item[0], s.item[1]) }) });
    } catch {
      toast.error(s.copyFail, { description: s.copyFailDesc });
    }
  };

  const share = async () => {
    try {
      await navigator.share({ title: s.title, text });
    } catch (e) {
      if (!(e instanceof DOMException && e.name === "AbortError")) void copy();
    }
  };

  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      title={s.title}
      description={items.length ? s.description : undefined}
      footer={
        items.length > 0 && (
          <div className="flex gap-2">
            <Button variant="outline" className="flex-1" onClick={copy} disabled={!pending.length}>
              <Copy aria-hidden /> {s.copy}
            </Button>
            {canShare && (
              <Button className="flex-1" onClick={share} disabled={!pending.length}>
                <Share2 aria-hidden /> {s.share}
              </Button>
            )}
          </div>
        )
      }
    >
      {items.length === 0 ? (
        <div className="rounded-2xl bg-basil-soft p-6 text-center text-basil-ink">
          <Check className="mx-auto size-8" aria-hidden />
          <p className="mt-2 font-semibold">{s.emptyTitle}</p>
          <p className="mt-1 text-sm">{s.emptyBody}</p>
        </div>
      ) : (
        <div className="rounded-2xl border border-line bg-bg p-4 font-mono text-sm shadow-inner">
          <p className="text-center text-[0.7rem] uppercase tracking-[0.2em] text-muted">{s.ticket}</p>
          <div className="ticket-edge my-3" />
          <ul className="grid gap-0.5">
            {items.map((item) => {
              const isChecked = Boolean(checked[item.name]);
              return (
                <li key={item.name}>
                  <label className="relative flex cursor-pointer items-start gap-3 rounded-lg px-2 py-2.5 hover:bg-surface-2">
                    <input
                      type="checkbox"
                      checked={isChecked}
                      onChange={(e) => setChecked((c) => ({ ...c, [item.name]: e.target.checked }))}
                      className="peer sr-only"
                    />
                    <span
                      className={cn(
                        "mt-0.5 grid size-5 shrink-0 place-items-center rounded-md border-2 transition-colors peer-focus-visible:ring-4 peer-focus-visible:ring-primary/30",
                        isChecked ? "border-basil bg-basil text-white" : "border-line-strong bg-surface",
                      )}
                      aria-hidden
                    >
                      {isChecked && <Check className="size-3.5" strokeWidth={3} />}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className={cn("block font-sans text-[0.95rem] font-semibold transition-colors", isChecked && "text-muted line-through")}>
                        {capitalize(item.name, tag)}
                      </span>
                      <span className="block text-xs leading-snug text-muted [overflow-wrap:anywhere]">{s.for} {item.recipes.join(", ")}</span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
          <div className="ticket-edge my-3" />
          <p className="flex justify-between text-xs text-muted">
            <span>{s.pending}</span>
            <span>
              {pending.length}/{items.length}
            </span>
          </p>
        </div>
      )}
    </Sheet>
  );
}
