"use client";

import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ArrowRight, ChefHat, RotateCcw, ShieldCheck, ShoppingBasket, Sparkles } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { useHealth } from "@/components/health-provider";
import { Button } from "@/components/ui/button";
import fallbackDemo from "@/data/demo.json";
import { useI18n } from "@/i18n/client";
import { fmt, plural } from "@/i18n/config";
import { api, describeError } from "@/lib/api";
import { ACCEPTED_TYPES, downscaleImage, makeThumbnail } from "@/lib/image";
import {
  clearHistory,
  loadHistory,
  saveHistoryEntry,
  saveLastMetrics,
  type HistoryEntry,
} from "@/lib/storage";
import type { DemoResponse, Ingredient, Preferences, RecipesResponse } from "@/lib/types";
import { formatMs } from "@/lib/utils";
import { HistoryPanel } from "./history-panel";
import { IngredientChips } from "./ingredient-chips";
import { OfflineNotice } from "./offline-notice";
import { PhotoStep } from "./photo-step";
import { PrefsStep } from "./prefs-step";
import { RecipeCard, RecipeSkeleton } from "./recipe-card";
import { ScanPreview } from "./scan-preview";
import { ShoppingSheet } from "./shopping-sheet";
import { Stepper } from "./stepper";

const DEFAULT_PREFS: Preferences = { diet: "ninguna", max_minutes: 40, servings: 2 };
const MAX_CLIENT_MB = 25;

export function NeveraApp() {
  const { status, refresh } = useHealth();
  const { t } = useI18n();
  const a = t.app;
  const [step, setStep] = useState(0);
  const [maxReached, setMaxReached] = useState(0);
  const [preview, setPreview] = useState<string | null>(null);
  const [thumb, setThumb] = useState<string | undefined>();
  const [analyzing, setAnalyzing] = useState(false);
  const [queueAhead, setQueueAhead] = useState(0);
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [prefs, setPrefs] = useState<Preferences>(DEFAULT_PREFS);
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<RecipesResponse | null>(null);
  const [demo, setDemo] = useState(false);
  const [offline, setOffline] = useState<string | null>(null);
  const [shopOpen, setShopOpen] = useState(false);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const entryId = useRef<string>("");
  const lastFile = useRef<File | null>(null);
  const topRef = useRef<HTMLDivElement>(null);

  const llmDown = status === "offline" || status === "api-down" || status === "degraded";

  const go = useCallback((i: number) => {
    setStep(i);
    setMaxReached((m) => Math.max(m, i));
    topRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reads localStorage after mount
    setHistory(loadHistory());
    if (new URLSearchParams(window.location.search).get("demo") === "1") void startDemo();
     
  }, []);

  useEffect(() => () => {
    if (preview?.startsWith("blob:")) URL.revokeObjectURL(preview);
  }, [preview]);

  useEffect(() => {
    if (!analyzing && !generating) return;
    let alive = true;
    // Without request ids, "waiting" approximates the requests ahead; it only decreases.
    let ahead = Infinity;
    const tick = async () => {
      try {
        const q = await api.queue();
        ahead = Math.min(ahead, q.active >= q.max_concurrent ? q.waiting : 0);
        if (alive) setQueueAhead(Number.isFinite(ahead) ? ahead : 0);
      } catch {
        /* queue state unavailable */
      }
    };
    const id = window.setInterval(tick, 2500);
    return () => {
      alive = false;
      window.clearInterval(id);
      setQueueAhead(0);
    };
  }, [analyzing, generating]);

  const persist = useCallback(
    (patch: Partial<HistoryEntry>) => {
      if (!entryId.current) return;
      const prev = loadHistory().find((e) => e.id === entryId.current);
      const entry: HistoryEntry = {
        id: entryId.current,
        at: new Date().toISOString(),
        thumb,
        ingredients,
        prefs,
        ...prev,
        ...patch,
      };
      setHistory(saveHistoryEntry(entry));
    },
    [ingredients, prefs, thumb],
  );

  const handleError = useCallback(
    (err: unknown, retry: () => void) => {
      const e = describeError(err, t.errors);
      if (e.status === 503 || e.status === 0) {
        setOffline(e.status === 0 ? e.message : null);
        void refresh();
      }
      const action = e.demoAvailable
        ? { label: a.toasts.demo, onClick: () => void startDemo() }
        : e.status === 413 || e.status === 415
          ? undefined
          : { label: a.toasts.retry, onClick: retry };
      toast.error(e.title, { description: e.message, action, duration: 8000 });
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [refresh, t],
  );

  const analyze = useCallback(
    async (file: File) => {
      if (!ACCEPTED_TYPES.includes(file.type) && !file.type.startsWith("image/")) {
        toast.error(a.toasts.notImage, { description: a.toasts.notImageDesc });
        return;
      }
      if (file.size > MAX_CLIENT_MB * 1024 * 1024) {
        toast.error(a.toasts.tooBig, { description: fmt(a.toasts.tooBigDesc, { n: MAX_CLIENT_MB }) });
        return;
      }
      lastFile.current = file;
      setOffline(null);
      setDemo(false);
      setResult(null);
      setPreview(URL.createObjectURL(file));
      setAnalyzing(true);
      try {
        const blob = await downscaleImage(file);
        const [res, t] = await Promise.all([api.analyze(blob, "nevera.jpg"), makeThumbnail(blob)]);
        setThumb(t);
        setIngredients(res.ingredients);
        saveLastMetrics({ analyze: { ...res.metrics, timings_ms: res.timings_ms }, demo: false });
        entryId.current = crypto.randomUUID?.() ?? String(Date.now());
        setHistory(
          saveHistoryEntry({ id: entryId.current, at: new Date().toISOString(), thumb: t, ingredients: res.ingredients, prefs }),
        );
        if (!res.ingredients.length) {
          toast.warning(a.toasts.noIngredients, { description: a.toasts.noIngredientsDesc });
        } else {
          toast.success(fmt(a.toasts.detected, { n: res.ingredients.length }), {
            description: fmt(a.toasts.detectedDesc, { time: formatMs(res.latency_ms), model: res.model }),
          });
        }
        go(1);
      } catch (err) {
        handleError(err, () => lastFile.current && void analyze(lastFile.current));
      } finally {
        setAnalyzing(false);
      }
    },
    [go, handleError, prefs, a],
  );

  const generate = useCallback(async () => {
    if (!ingredients.length) return;
    setOffline(null);
    setDemo(false);
    setGenerating(true);
    setResult(null);
    go(3);
    try {
      const res = await api.recipes(
        ingredients.map((i) => i.name),
        prefs,
      );
      setResult(res);
      saveLastMetrics({ recipes: res.metrics, demo: false });
      if (!entryId.current) entryId.current = crypto.randomUUID?.() ?? String(Date.now());
      persist({ recipes: res, ingredients, prefs });
      if (!res.recipes.length) toast.warning(a.toasts.noRecipes, { description: a.toasts.noRecipesDesc });
    } catch (err) {
      setStep(2);
      handleError(err, () => void generate());
    } finally {
      setGenerating(false);
    }
  }, [go, handleError, ingredients, persist, prefs, a]);

  async function startDemo() {
    let data: DemoResponse;
    try {
      data = await api.demo();
    } catch {
      data = fallbackDemo as DemoResponse;
    }
    setOffline(null);
    setDemo(true);
    setPreview(null);
    setThumb(undefined);
    setIngredients(data.ingredients);
    setPrefs(data.prefs);
    setResult(data.recipes);
    saveLastMetrics({ recipes: data.recipes.metrics, demo: true });
    entryId.current = "demo";
    setHistory(
      saveHistoryEntry({ id: "demo", at: new Date().toISOString(), ingredients: data.ingredients, prefs: data.prefs, recipes: data.recipes, demo: true }),
    );
    setMaxReached(3);
    setStep(3);
    topRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  const reset = () => {
    setStep(0);
    setMaxReached(0);
    setPreview(null);
    setIngredients([]);
    setResult(null);
    setDemo(false);
    entryId.current = "";
  };

  const openHistory = (e: HistoryEntry) => {
    entryId.current = e.id;
    setIngredients(e.ingredients);
    if (e.prefs) setPrefs(e.prefs);
    setThumb(e.thumb);
    setPreview(e.thumb ?? null);
    setResult(e.recipes ?? null);
    setDemo(Boolean(e.demo));
    const target = e.recipes ? 3 : 1;
    setMaxReached(target);
    setStep(target);
  };

  return (
    <div ref={topRef} className="mx-auto max-w-5xl scroll-mt-24 px-4 pb-10 pt-8 sm:px-6 sm:pt-12">
      <div className="mb-8">
        <p className="eyebrow">{a.eyebrow}</p>
        <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">{a.title}</h1>
        {a.contentNote && <p className="mt-3 max-w-2xl text-sm text-muted">{a.contentNote}</p>}
      </div>

      <div className="rounded-[var(--radius-xl)] border border-line bg-surface/60 p-4 shadow-sm sm:p-5">
        <Stepper current={step} maxReached={analyzing || generating ? step : maxReached} onSelect={go} />
      </div>

      <AnimatePresence>
        {(offline !== null || (llmDown && step < 3 && !demo)) && (
          <div className="mt-6">
            <OfflineNotice
              message={offline || undefined}
              onDemo={() => void startDemo()}
              onRetry={() => {
                setOffline(null);
                void refresh();
              }}
            />
          </div>
        )}
      </AnimatePresence>

      <div className="mt-8">
        <AnimatePresence mode="wait">
          <motion.section
            key={`${step}-${analyzing}`}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
            aria-label={a.recipes.sectionLabels[step]}
          >
            {step === 0 &&
              (analyzing && preview ? (
                <ScanPreview src={preview} queueAhead={queueAhead} />
              ) : (
                <PhotoStep
                  onFile={(f) => void analyze(f)}
                  onDemo={() => void startDemo()}
                  onManual={() => {
                    setIngredients([]);
                    entryId.current = crypto.randomUUID?.() ?? String(Date.now());
                    go(1);
                  }}
                >
                  <HistoryPanel
                    entries={history}
                    onOpen={openHistory}
                    onClear={() => {
                      clearHistory();
                      setHistory([]);
                    }}
                  />
                </PhotoStep>
              ))}

            {step === 1 && (
              <div className="grid gap-8 md:grid-cols-[1fr_15rem]">
                <div>
                  <h2 className="text-3xl font-semibold">{a.ingredients.title}</h2>
                  <p className="mt-2 text-ink-soft">{a.ingredients.body}</p>
                  <div className="mt-6">
                    <IngredientChips items={ingredients} onChange={setIngredients} />
                  </div>
                  {ingredients.length === 0 && (
                    <p className="mt-4 text-sm text-muted">{a.ingredients.empty}</p>
                  )}
                </div>
                <aside className="flex flex-col gap-4 md:pt-2">
                  {preview && (
                    // eslint-disable-next-line @next/next/no-img-element -- local blob URL
                    <img src={preview} alt={a.ingredients.photoAlt} className="hidden max-h-56 w-full rounded-2xl border border-line object-cover md:block" />
                  )}
                  <ul className="grid gap-1.5 text-xs text-muted" aria-label={a.ingredients.legend}>
                    <li className="flex items-center gap-2"><span className="size-2 rounded-full bg-basil" /> {a.ingredients.high}</li>
                    <li className="flex items-center gap-2"><span className="size-2 rounded-full bg-saffron" /> {a.ingredients.medium}</li>
                    <li className="flex items-center gap-2"><span className="size-2 rounded-full bg-saffron/40 ring-1 ring-saffron" /> {a.ingredients.low}</li>
                  </ul>
                </aside>
                <StepNav onBack={() => go(0)} backLabel={a.ingredients.back} onNext={() => go(2)} nextLabel={a.ingredients.next} disabled={!ingredients.length} />
              </div>
            )}

            {step === 2 && (
              <div>
                <h2 className="text-3xl font-semibold">{a.prefs.title}</h2>
                <p className="mt-2 text-ink-soft">{fmt(a.prefs.body, { n: ingredients.length })}</p>
                <div className="mt-8 rounded-[var(--radius-lg)] border border-line bg-surface p-5 sm:p-7">
                  <PrefsStep prefs={prefs} onChange={setPrefs} />
                </div>
                <StepNav
                  onBack={() => go(1)}
                  backLabel={a.prefs.back}
                  onNext={() => void generate()}
                  nextLabel={a.prefs.generate}
                  nextIcon={<Sparkles aria-hidden />}
                  disabled={generating || !ingredients.length}
                />
              </div>
            )}

            {step === 3 && (
              <RecipesView
                result={result}
                generating={generating}
                demo={demo}
                queueAhead={queueAhead}
                onShop={() => setShopOpen(true)}
                onPrefs={() => go(2)}
                onReset={reset}
              />
            )}
          </motion.section>
        </AnimatePresence>
      </div>

      <ShoppingSheet open={shopOpen} onOpenChange={setShopOpen} items={result?.shopping_list ?? []} />
    </div>
  );
}

function StepNav({
  onBack,
  backLabel,
  onNext,
  nextLabel,
  nextIcon,
  disabled,
}: {
  onBack: () => void;
  backLabel: string;
  onNext: () => void;
  nextLabel: string;
  nextIcon?: React.ReactNode;
  disabled?: boolean;
}) {
  return (
    <div className="col-span-full mt-8 flex items-center justify-between gap-3 border-t border-line pt-6">
      <Button variant="ghost" onClick={onBack}>
        <ArrowLeft aria-hidden /> {backLabel}
      </Button>
      <Button size="lg" onClick={onNext} disabled={disabled}>
        {nextLabel} {nextIcon ?? <ArrowRight aria-hidden />}
      </Button>
    </div>
  );
}

function RecipesView({
  result,
  generating,
  demo,
  queueAhead,
  onShop,
  onPrefs,
  onReset,
}: {
  result: RecipesResponse | null;
  generating: boolean;
  demo: boolean;
  queueAhead: number;
  onShop: () => void;
  onPrefs: () => void;
  onReset: () => void;
}) {
  const { t } = useI18n();
  const r = t.app.recipes;
  const LOADING_MSGS = r.loading;
  const [msg, setMsg] = useState(0);
  useEffect(() => {
    if (!generating) return;
    const id = window.setInterval(() => setMsg((m) => Math.min(m + 1, LOADING_MSGS.length - 1)), 4000);
    return () => {
      window.clearInterval(id);
      setMsg(0);
    };
  }, [generating, LOADING_MSGS.length]);

  if (generating || !result) {
    return (
      <div role="status" aria-live="polite">
        <div className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-primary-soft text-primary-soft-ink">
            <ChefHat className="size-6 animate-[float-y_1.8s_ease-in-out_infinite]" aria-hidden />
          </span>
          <div>
            <p className="font-display text-xl font-semibold">
              {queueAhead > 0 ? fmt(r.waiting, { n: queueAhead }) : LOADING_MSGS[msg]}
            </p>
            <p className="text-sm text-muted">{r.loadingSub}</p>
          </div>
        </div>
        <div className="mt-8 grid gap-5 lg:grid-cols-3">
          <RecipeSkeleton />
          <RecipeSkeleton />
          <RecipeSkeleton />
        </div>
      </div>
    );
  }

  const v = result.validation;
  const fixed = v.missing_fixed;
  const discarded = v.discarded.length;

  return (
    <div>
      {demo && (
        <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-saffron/50 bg-saffron-soft px-3.5 py-1.5 text-sm font-semibold text-saffron-ink">
          <Sparkles className="size-4" aria-hidden /> {r.demoBadge}
        </p>
      )}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-3xl font-semibold">
            {result.recipes.length === 1 ? r.countOne : result.recipes.length ? fmt(r.count, { n: result.recipes.length }) : r.none}
          </h2>
          <p className="mt-1 text-sm text-muted">
            {result.metrics.model} · {formatMs(result.metrics.latency_ms)}
            {result.metrics.tokens_per_second ? ` · ${result.metrics.tokens_per_second} tok/s` : ""}
            {result.metrics.attempts > 1 ? fmt(r.attempts, { n: result.metrics.attempts }) : ""}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={onPrefs}>
            {r.adjust}
          </Button>
          <Button variant="secondary" onClick={onShop}>
            <ShoppingBasket aria-hidden /> {r.shopping}
            {result.shopping_list.length > 0 && (
              <span className="ml-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-primary px-1.5 text-xs text-primary-ink">
                {result.shopping_list.length}
              </span>
            )}
          </Button>
        </div>
      </div>

      {(fixed > 0 || discarded > 0) && (
        <div className="mt-5 flex items-start gap-3 rounded-2xl border border-basil/30 bg-basil-soft/50 p-4 text-sm text-basil-ink">
          <ShieldCheck className="mt-0.5 size-5 shrink-0" aria-hidden />
          <div>
            <p className="font-semibold">{r.validationTitle}</p>
            <p className="mt-0.5">
              {fixed > 0 && fmt(r.fixed, { n: fixed, recipes: plural(fixed, r.recipe[0], r.recipe[1]) })}
              {discarded > 0 &&
                fmt(r.discarded, { n: discarded, list: v.discarded.map((d) => `“${d.title}” (${d.reason.toLowerCase()})`).join("; ") })}
            </p>
          </div>
        </div>
      )}

      {result.recipes.length === 0 ? (
        <div className="mt-8 rounded-[var(--radius-lg)] border border-dashed border-line-strong p-10 text-center">
          <p className="font-display text-2xl font-semibold">{r.noneTitle}</p>
          <p className="mt-2 text-ink-soft">{r.noneBody}</p>
          <Button className="mt-6" onClick={onPrefs}>
            {r.adjustPrefs}
          </Button>
        </div>
      ) : (
        <div className="mt-8 grid items-start gap-5 lg:grid-cols-3">
          {result.recipes.map((r, i) => (
            <RecipeCard key={r.title} recipe={r} index={i} />
          ))}
        </div>
      )}

      <div className="mt-10 flex justify-center">
        <Button variant="ghost" onClick={onReset}>
          <RotateCcw aria-hidden /> {r.restart}
        </Button>
      </div>
    </div>
  );
}
