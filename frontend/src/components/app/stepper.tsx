"use client";

import { Check } from "lucide-react";
import { motion } from "framer-motion";
import { useI18n } from "@/i18n/client";
import { fmt } from "@/i18n/config";
import { cn } from "@/lib/utils";

export function Stepper({
  current,
  maxReached,
  onSelect,
}: {
  current: number;
  maxReached: number;
  onSelect: (i: number) => void;
}) {
  const { t } = useI18n();
  const STEPS = t.app.steps;
  const s = t.app.stepper;
  return (
    <nav aria-label={s.label}>
      <ol className="flex items-center gap-1.5 sm:gap-2">
        {STEPS.map((label, i) => {
          const done = i < current;
          const active = i === current;
          const reachable = i <= maxReached && !active;
          return (
            <li key={label} className="flex flex-1 items-center gap-1.5 sm:gap-2">
              <button
                type="button"
                disabled={!reachable}
                onClick={() => onSelect(i)}
                aria-current={active ? "step" : undefined}
                aria-label={fmt(s.step, { n: i + 1, label }) + (done ? s.done : "")}
                className={cn(
                  "group flex min-w-0 items-center gap-2 rounded-full py-1 pr-2 text-left transition-colors",
                  reachable && "cursor-pointer hover:bg-surface-2",
                )}
              >
                <span
                  className={cn(
                    "grid size-8 shrink-0 place-items-center rounded-full border text-sm font-semibold transition-colors",
                    active && "border-primary bg-primary text-primary-ink shadow-md",
                    done && "border-basil bg-basil-soft text-basil-ink",
                    !active && !done && "border-line-strong bg-surface text-muted",
                  )}
                >
                  {done ? <Check className="size-4" strokeWidth={3} /> : i + 1}
                </span>
                <span
                  className={cn(
                    "hidden truncate text-sm font-semibold sm:block",
                    active ? "text-ink" : done ? "text-ink-soft" : "text-muted",
                  )}
                >
                  {label}
                </span>
              </button>
              {i < STEPS.length - 1 && (
                <span className="relative h-0.5 flex-1 overflow-hidden rounded-full bg-line">
                  <motion.span
                    className="absolute inset-y-0 left-0 bg-basil"
                    initial={false}
                    animate={{ width: done ? "100%" : "0%" }}
                    transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
                  />
                </span>
              )}
            </li>
          );
        })}
      </ol>
      <p className="mt-3 text-sm text-muted sm:hidden">
        {fmt(s.of, { n: current + 1, total: STEPS.length })} <span className="font-semibold text-ink">{STEPS[current]}</span>
      </p>
    </nav>
  );
}
