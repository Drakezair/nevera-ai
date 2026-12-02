"use client";

import { Leaf, MilkOff, Sprout, UtensilsCrossed, WheatOff } from "lucide-react";
import { NumberStepper } from "@/components/ui/number-stepper";
import { Segmented } from "@/components/ui/segmented";
import { Slider } from "@/components/ui/slider";
import { useI18n } from "@/i18n/client";
import { fmt, plural } from "@/i18n/config";
import type { Diet, Preferences } from "@/lib/types";

const DIETS: { value: Diet; icon: React.ComponentType<{ className?: string }> }[] = [
  { value: "ninguna", icon: UtensilsCrossed },
  { value: "vegetariana", icon: Leaf },
  { value: "vegana", icon: Sprout },
  { value: "sin gluten", icon: WheatOff },
  { value: "sin lactosa", icon: MilkOff },
];

function timeBucket(m: number) {
  if (m <= 15) return 0;
  if (m <= 30) return 1;
  if (m <= 60) return 2;
  return 3;
}

export function PrefsStep({ prefs, onChange }: { prefs: Preferences; onChange: (p: Preferences) => void }) {
  const { t } = useI18n();
  const p = t.app.prefs;
  return (
    <div className="grid gap-8">
      <fieldset>
        <legend className="text-lg font-semibold">{p.diet}</legend>
        <p className="mt-0.5 text-sm text-muted">{p.dietHint}</p>
        <Segmented
          className="mt-3"
          label={p.diet}
          value={prefs.diet}
          onChange={(diet) => onChange({ ...prefs, diet })}
          options={DIETS.map((d) => ({ ...d, label: p.diets[d.value] }))}
        />
      </fieldset>

      <div className="grid gap-8 md:grid-cols-[1.4fr_1fr]">
        <fieldset>
          <legend className="text-lg font-semibold">{p.time}</legend>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="font-display text-4xl font-semibold tabular-nums">{prefs.max_minutes}</span>
            <span className="text-muted">min · {p.timeLabels[timeBucket(prefs.max_minutes)]}</span>
          </div>
          <Slider
            className="mt-3"
            label={p.timeAria}
            valueText={fmt(p.minutes, { n: prefs.max_minutes })}
            value={prefs.max_minutes}
            min={10}
            max={120}
            step={5}
            onChange={(max_minutes) => onChange({ ...prefs, max_minutes })}
          />
          <div className="mt-1.5 flex justify-between font-mono text-xs text-muted" aria-hidden>
            <span>10</span>
            <span>60</span>
            <span>120</span>
          </div>
        </fieldset>

        <fieldset>
          <legend className="text-lg font-semibold">{p.servings}</legend>
          <p className="mt-0.5 text-sm text-muted">{p.servingsHint}</p>
          <NumberStepper
            className="mt-3"
            label={p.servings}
            lessLabel={p.less}
            moreLabel={p.more}
            value={prefs.servings}
            min={1}
            max={8}
            unit={(n) => plural(n, p.person[0], p.person[1])}
            onChange={(servings) => onChange({ ...prefs, servings })}
          />
        </fieldset>
      </div>
    </div>
  );
}
