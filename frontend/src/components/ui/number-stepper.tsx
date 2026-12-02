"use client";

import { Minus, Plus } from "lucide-react";
import { cn } from "@/lib/utils";

export function NumberStepper({
  value,
  onChange,
  min,
  max,
  label,
  unit,
  lessLabel,
  moreLabel,
  className,
}: {
  value: number;
  onChange: (v: number) => void;
  min: number;
  max: number;
  label: string;
  unit: (n: number) => string;
  lessLabel: string;
  moreLabel: string;
  className?: string;
}) {
  const btn =
    "grid size-11 place-items-center rounded-xl text-ink-soft transition-colors hover:bg-surface-2 hover:text-ink active:scale-95 disabled:opacity-35 disabled:hover:bg-transparent";
  return (
    <div
      role="group"
      aria-label={label}
      className={cn("inline-flex items-center gap-1 rounded-[1.1rem] border border-line bg-surface p-1", className)}
    >
      <button type="button" className={btn} onClick={() => onChange(Math.max(min, value - 1))} disabled={value <= min} aria-label={lessLabel}>
        <Minus className="size-4" />
      </button>
      <output aria-live="polite" className="min-w-24 text-center">
        <span className="font-display text-2xl font-semibold tabular-nums">{value}</span>
        <span className="ml-1.5 text-sm text-muted">{unit(value)}</span>
      </output>
      <button type="button" className={btn} onClick={() => onChange(Math.min(max, value + 1))} disabled={value >= max} aria-label={moreLabel}>
        <Plus className="size-4" />
      </button>
    </div>
  );
}
