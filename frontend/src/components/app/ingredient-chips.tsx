"use client";

import { AnimatePresence, motion } from "framer-motion";
import { CircleHelp, Plus, X } from "lucide-react";
import { useId, useMemo, useRef, useState } from "react";
import { Tooltip } from "@/components/ui/tooltip";
import { INGREDIENT_CATALOG } from "@/lib/catalog";
import type { Ingredient } from "@/lib/types";
import { useI18n } from "@/i18n/client";
import { fmt } from "@/i18n/config";
import { cn } from "@/lib/utils";

const fold = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();

export function IngredientChips({
  items,
  onChange,
}: {
  items: Ingredient[];
  onChange: (items: Ingredient[]) => void;
}) {
  const { t } = useI18n();
  const c = t.app.ingredients;
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listId = useId();

  const have = useMemo(() => new Set(items.map((i) => fold(i.name))), [items]);
  const suggestions = useMemo(() => {
    const q = fold(query);
    if (!q) return [];
    return INGREDIENT_CATALOG.filter((c) => !have.has(fold(c)))
      .filter((c) => fold(c).includes(q))
      .sort((a, b) => Number(!fold(a).startsWith(q)) - Number(!fold(b).startsWith(q)))
      .slice(0, 6);
  }, [query, have]);

  const add = (raw: string) => {
    const name = raw.trim().toLowerCase().slice(0, 40);
    if (!name || have.has(fold(name)) || items.length >= 40) {
      setQuery("");
      return;
    }
    onChange([...items, { name, confidence: "alta" }]);
    setQuery("");
    setActive(0);
    inputRef.current?.focus();
  };

  const remove = (name: string) => onChange(items.filter((i) => i.name !== name));

  return (
    <div>
      <ul className="flex flex-wrap gap-2" aria-label={c.listLabel}>
        <AnimatePresence initial={false}>
          {items.map((it) => {
            const low = it.confidence === "baja";
            return (
              <motion.li
                key={it.name}
                layout
                initial={{ opacity: 0, scale: 0.85 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.8, transition: { duration: 0.15 } }}
                transition={{ type: "spring", stiffness: 500, damping: 32 }}
                className={cn(
                  "group inline-flex h-10 items-center gap-1.5 rounded-full border bg-surface pl-3.5 pr-1 text-[0.95rem] font-medium shadow-sm",
                  low ? "border-dashed border-saffron bg-saffron-soft/50" : "border-line",
                )}
              >
                <span
                  className={cn(
                    "size-2 rounded-full",
                    it.confidence === "alta" ? "bg-basil" : it.confidence === "media" ? "bg-saffron" : "bg-saffron/40 ring-1 ring-saffron",
                  )}
                  aria-hidden
                />
                <span>{it.name}</span>
                {it.quantity && <span className="text-sm text-muted">· {it.quantity}</span>}
                {low && (
                  <Tooltip content={c.lowTip}>
                    <button type="button" className="grid size-6 place-items-center rounded-full text-saffron-ink" aria-label={fmt(c.lowAria, { name: it.name })}>
                      <CircleHelp className="size-4" />
                    </button>
                  </Tooltip>
                )}
                <button
                  type="button"
                  onClick={() => remove(it.name)}
                  className="grid size-8 place-items-center rounded-full text-muted transition-colors hover:bg-primary-soft hover:text-primary-soft-ink"
                  aria-label={fmt(c.remove, { name: it.name })}
                >
                  <X className="size-4" />
                </button>
              </motion.li>
            );
          })}
        </AnimatePresence>
      </ul>

      <div className="relative mt-5">
        <label htmlFor={`${listId}-input`} className="sr-only">
          {c.addLabel}
        </label>
        <div className="flex items-center gap-2 rounded-2xl border border-line-strong bg-surface p-1.5 pl-4 shadow-sm focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/15">
          <Plus className="size-5 shrink-0 text-muted" aria-hidden />
          <input
            ref={inputRef}
            id={`${listId}-input`}
            role="combobox"
            aria-expanded={open && suggestions.length > 0}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={open && suggestions[active] ? `${listId}-${active}` : undefined}
            autoComplete="off"
            value={query}
            placeholder={c.placeholder}
            className="h-10 min-w-0 flex-1 bg-transparent text-base outline-none placeholder:text-muted"
            onChange={(e) => {
              setQuery(e.target.value);
              setOpen(true);
              setActive(0);
            }}
            onFocus={() => setOpen(true)}
            onBlur={() => window.setTimeout(() => setOpen(false), 120)}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActive((a) => Math.min(a + 1, suggestions.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActive((a) => Math.max(a - 1, 0));
              } else if (e.key === "Enter" || e.key === ",") {
                e.preventDefault();
                add(open && suggestions[active] ? suggestions[active] : query);
              } else if (e.key === "Escape") {
                setOpen(false);
              } else if (e.key === "Backspace" && !query && items.length) {
                remove(items[items.length - 1].name);
              }
            }}
          />
          <button
            type="button"
            onClick={() => add(query)}
            disabled={!query.trim()}
            className="h-10 rounded-xl bg-ink px-4 text-sm font-semibold text-bg transition-opacity disabled:opacity-30"
          >
            {c.add}
          </button>
        </div>
        {open && suggestions.length > 0 && (
          <ul
            id={listId}
            role="listbox"
            className="absolute inset-x-0 top-full z-20 mt-2 overflow-hidden rounded-2xl border border-line bg-surface p-1.5 shadow-lg"
          >
            {suggestions.map((s, i) => (
              <li
                key={s}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={i === active}
                onMouseDown={(e) => {
                  e.preventDefault();
                  add(s);
                }}
                onMouseEnter={() => setActive(i)}
                className={cn("cursor-pointer rounded-xl px-3 py-2.5", i === active && "bg-surface-2")}
              >
                {s}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
