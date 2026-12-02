"use client";

import { Slider as S } from "radix-ui";
import { cn } from "@/lib/utils";

export function Slider({
  value,
  onChange,
  min,
  max,
  step = 1,
  label,
  valueText,
  className,
}: {
  value: number;
  onChange: (v: number) => void;
  min: number;
  max: number;
  step?: number;
  label: string;
  valueText?: string;
  className?: string;
}) {
  return (
    <S.Root
      value={[value]}
      onValueChange={([v]) => onChange(v)}
      min={min}
      max={max}
      step={step}
      className={cn("relative flex h-8 w-full touch-none select-none items-center", className)}
    >
      <S.Track className="relative h-2 grow overflow-hidden rounded-full bg-surface-2 ring-1 ring-inset ring-line">
        <S.Range className="absolute h-full rounded-full bg-primary" />
      </S.Track>
      <S.Thumb
        aria-label={label}
        aria-valuetext={valueText}
        className="block size-6 rounded-full border-2 border-primary bg-surface shadow-md transition-transform hover:scale-110 focus-visible:scale-110 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 active:scale-95"
      />
    </S.Root>
  );
}
