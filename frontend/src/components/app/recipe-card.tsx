"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Check, ChevronDown, Clock, Gauge, ShieldCheck, ShoppingBasket, Users } from "lucide-react";
import { useId, useState } from "react";
import type { Recipe } from "@/lib/types";
import { useI18n } from "@/i18n/client";
import { fmt, plural } from "@/i18n/config";
import { cn } from "@/lib/utils";

const DIFF: Record<Recipe["difficulty"], number> = { fácil: 1, media: 2, difícil: 3 };

export function RecipeCard({ recipe, index }: { recipe: Recipe; index: number }) {
  const { t } = useI18n();
  const c = t.app.card;
  const [open, setOpen] = useState(false);
  const stepsId = useId();
  const pct = recipe.total_count ? Math.round((recipe.have_count / recipe.total_count) * 100) : 0;
  const complete = recipe.missing.length === 0;

  return (
    <motion.article
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.08, duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
      className="flex flex-col overflow-hidden rounded-[var(--radius-lg)] border border-line bg-surface shadow-sm transition-shadow hover:shadow-md"
    >
      <div className="p-5 sm:p-6">
        <div className="flex items-start justify-between gap-3">
          <span className="eyebrow">{fmt(c.recipe, { n: index + 1 })}</span>
          {complete ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-basil-soft px-2.5 py-1 text-xs font-semibold text-basil-ink">
              <Check className="size-3.5" aria-hidden /> {c.haveAll}
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-primary-soft px-2.5 py-1 text-xs font-semibold text-primary-soft-ink">
              <ShoppingBasket className="size-3.5" aria-hidden /> {fmt(c.missing, { n: recipe.missing.length })}
            </span>
          )}
        </div>
        <h3 className="mt-2 text-[1.6rem] font-semibold leading-tight">{recipe.title}</h3>
        <p className="mt-2 leading-relaxed text-ink-soft">{recipe.description}</p>

        <dl className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm text-ink-soft">
          <div className="inline-flex items-center gap-1.5">
            <Clock className="size-4 text-muted" aria-hidden />
            <dt className="sr-only">{c.time}</dt>
            <dd className="font-semibold">{recipe.minutes} min</dd>
          </div>
          <div className="inline-flex items-center gap-1.5">
            <Gauge className="size-4 text-muted" aria-hidden />
            <dt className="sr-only">{c.difficulty}</dt>
            <dd className="inline-flex items-center gap-1.5 font-semibold capitalize">
              {c.difficulties[recipe.difficulty] ?? recipe.difficulty}
              <span className="inline-flex gap-0.5" aria-hidden>
                {[1, 2, 3].map((n) => (
                  <span key={n} className={cn("h-2.5 w-1 rounded-full", n <= DIFF[recipe.difficulty] ? "bg-primary" : "bg-line-strong")} />
                ))}
              </span>
            </dd>
          </div>
          <div className="inline-flex items-center gap-1.5">
            <Users className="size-4 text-muted" aria-hidden />
            <dt className="sr-only">{c.servings}</dt>
            <dd className="font-semibold">{recipe.servings} {plural(recipe.servings, c.serving[0], c.serving[1])}</dd>
          </div>
        </dl>

        <div className="mt-5">
          <div className="flex items-baseline justify-between text-sm">
            <span className="font-semibold">
              {fmt(c.have, { have: recipe.have_count, total: recipe.total_count })}
            </span>
            <span className="font-mono text-xs text-muted">{pct}%</span>
          </div>
          <div
            className="mt-2 h-2 overflow-hidden rounded-full bg-surface-2"
            role="progressbar"
            aria-valuenow={recipe.have_count}
            aria-valuemin={0}
            aria-valuemax={recipe.total_count}
            aria-label={c.haveAria}
          >
            <motion.div
              className="h-full rounded-full bg-basil"
              initial={{ width: 0 }}
              animate={{ width: `${pct}%` }}
              transition={{ delay: 0.2 + index * 0.08, duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
            />
          </div>
        </div>

        <ul className="mt-5 flex flex-wrap gap-1.5" aria-label={c.ingredientsAria}>
          {recipe.ingredients.map((ing) => (
            <li
              key={ing.name}
              className={cn(
                "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[0.85rem]",
                ing.have ? "bg-surface-2 text-ink-soft" : "bg-primary-soft font-semibold text-primary-soft-ink ring-1 ring-primary/25",
              )}
            >
              {ing.have ? <Check className="size-3.5 text-basil" aria-hidden /> : <span aria-hidden>+</span>}
              {ing.name}
              {ing.quantity && <span className="opacity-70">· {ing.quantity}</span>}
              <span className="sr-only">{ing.have ? c.youHave : c.youMiss}</span>
            </li>
          ))}
        </ul>

        {recipe.corrections.length > 0 && (
          <p className="mt-4 flex items-start gap-2 rounded-xl bg-basil-soft/60 px-3 py-2 text-xs text-basil-ink">
            <ShieldCheck className="mt-px size-4 shrink-0" aria-hidden />
            <span>
              <strong className="font-semibold">{c.validated}</strong> {recipe.corrections.join(" · ")}
            </span>
          </p>
        )}
      </div>

      <div className="mt-auto border-t border-line">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          aria-controls={stepsId}
          className="flex w-full items-center justify-between px-5 py-4 text-sm font-semibold transition-colors hover:bg-surface-2 sm:px-6"
        >
          {open ? c.hideSteps : fmt(c.showSteps, { n: recipe.steps.length })}
          <ChevronDown className={cn("size-5 transition-transform duration-300", open && "rotate-180")} aria-hidden />
        </button>
        <AnimatePresence initial={false}>
          {open && (
            <motion.div
              id={stepsId}
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
              className="overflow-hidden"
            >
              <ol className="grid gap-3 px-5 pb-6 sm:px-6">
                {recipe.steps.map((s, i) => (
                  <li key={i} className="flex gap-3">
                    <span className="grid size-7 shrink-0 place-items-center rounded-full bg-ink font-mono text-xs font-semibold text-bg">
                      {i + 1}
                    </span>
                    <p className="pt-0.5 leading-relaxed text-ink-soft">{s}</p>
                  </li>
                ))}
              </ol>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.article>
  );
}

export function RecipeSkeleton() {
  return (
    <div className="overflow-hidden rounded-[var(--radius-lg)] border border-line bg-surface p-6" aria-hidden>
      <div className="skeleton h-3 w-20" />
      <div className="skeleton mt-4 h-7 w-4/5" />
      <div className="skeleton mt-3 h-4 w-full" />
      <div className="skeleton mt-2 h-4 w-2/3" />
      <div className="mt-5 flex gap-4">
        <div className="skeleton h-4 w-16" />
        <div className="skeleton h-4 w-16" />
        <div className="skeleton h-4 w-20" />
      </div>
      <div className="skeleton mt-6 h-2 w-full rounded-full" />
      <div className="mt-5 flex flex-wrap gap-1.5">
        {[56, 72, 64, 88, 60].map((w) => (
          <div key={w} className="skeleton h-7 rounded-full" style={{ width: w }} />
        ))}
      </div>
    </div>
  );
}
