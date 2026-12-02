"use client";

import { AlertTriangle, CloudOff, Database, ExternalLink, Terminal } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import snapshot from "@/data/evals-snapshot.json";
import { useI18n } from "@/i18n/client";
import { fmt } from "@/i18n/config";
import { api } from "@/lib/api";
import type { EvalRun, EvalsResponse } from "@/lib/types";
import { cn, formatMs } from "@/lib/utils";

const SERIES = [
  { key: "precision", color: "bg-viz-1", swatch: "var(--viz-1)" },
  { key: "recall", color: "bg-viz-2", swatch: "var(--viz-2)" },
  { key: "f1", color: "bg-viz-3", swatch: "var(--viz-3)" },
] as const;

const DATASET_ORDER = ["openimages", "photos", "synthetic"];
const OPEN_IMAGES_URL = "https://storage.googleapis.com/openimages/web/index.html";

function datasetOf(r: EvalRun): string {
  return r.dataset ?? r.vision?.dataset.split("/").pop() ?? (r.synthetic ? "synthetic" : "unknown");
}

function datasetsIn(runs: EvalRun[]): string[] {
  const found = [...new Set(runs.filter((r) => r.vision).map(datasetOf))];
  const rank = (d: string) => (DATASET_ORDER.includes(d) ? DATASET_ORDER.indexOf(d) : DATASET_ORDER.length);
  return found.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
}

function latestByModel(runs: EvalRun[], dataset: string) {
  const map = new Map<string, EvalRun>();
  for (const r of runs) if (r.vision && datasetOf(r) === dataset) map.set(`${r.vision_model}·${r.mode}`, r);
  return [...map.values()].sort((a, b) => a.vision_model.localeCompare(b.vision_model));
}

function Legend() {
  const { t } = useI18n();
  return (
    <ul className="flex flex-wrap gap-4 text-sm text-ink-soft" aria-label={t.ui.legend}>
      {SERIES.map((s) => (
        <li key={s.key} className="inline-flex items-center gap-2">
          <span className="size-3 rounded-[3px]" style={{ background: s.swatch }} aria-hidden />
          {t.evals.series[s.key]}
        </li>
      ))}
    </ul>
  );
}

function Bar({ value, max, color, label }: { value: number; max: number; color: string; label: string }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div className="group relative flex items-center gap-3" tabIndex={0} aria-label={label}>
      <div className="h-3.5 flex-1 rounded-r-[4px] bg-transparent">
        <div className={cn("h-full rounded-r-[4px] transition-[filter] group-hover:brightness-110", color)} style={{ width: `${pct}%` }} />
      </div>
      <span className="w-12 text-right font-mono text-xs tabular-nums text-ink-soft">{value.toFixed(2)}</span>
      <span className="pointer-events-none absolute -top-9 left-1/3 z-10 whitespace-nowrap rounded-lg bg-ink px-2.5 py-1.5 text-xs text-bg opacity-0 shadow-lg transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
        {label}
      </span>
    </div>
  );
}

function Stat({ label, value, sub, tone }: { label: string; value: string; sub: string; tone?: "basil" | "primary" }) {
  return (
    <div className="rounded-[var(--radius-lg)] border border-line bg-surface p-5">
      <p className="eyebrow">{label}</p>
      <p className={cn("mt-2 font-display text-4xl font-semibold tabular-nums", tone === "basil" && "text-basil-ink", tone === "primary" && "text-primary")}>
        {value}
      </p>
      <p className="mt-1 text-sm text-muted">{sub}</p>
    </div>
  );
}

function Dumbbell({ label, before, after }: { label: string; before: number | null; after: number | null }) {
  const { t } = useI18n();
  if (before == null || after == null) return null;
  const lo = Math.min(before, after);
  const hi = Math.max(before, after);
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <p className="font-semibold">{label}</p>
        <p className="font-mono text-sm tabular-nums">
          <span className="text-muted">{before}%</span> → <span className="font-semibold text-basil-ink">{after}%</span>
        </p>
      </div>
      <div className="relative mt-3 h-6" role="img" aria-label={fmt(t.evals.dumbbellAria, { label, before, after })}>
        <div className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-line" />
        {[0, 50, 100].map((t) => (
          <span key={t} className="absolute top-1/2 h-2 w-px -translate-y-1/2 bg-line-strong" style={{ left: `${t}%` }} aria-hidden />
        ))}
        <div className="absolute top-1/2 h-1.5 -translate-y-1/2 rounded-full bg-basil/35" style={{ left: `${lo}%`, width: `${hi - lo}%` }} />
        <span className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface bg-muted" style={{ left: `${before}%` }} />
        <span className="absolute top-1/2 size-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface bg-basil shadow" style={{ left: `${after}%` }} />
      </div>
      <div className="mt-1 flex justify-between font-mono text-[0.68rem] text-muted" aria-hidden>
        <span>0%</span>
        <span>100%</span>
      </div>
    </div>
  );
}

export function EvalsView() {
  const { t: dict, tag } = useI18n();
  const t = dict.evals;
  const [data, setData] = useState<EvalsResponse | null>(null);
  const [source, setSource] = useState<"live" | "snapshot" | "loading">("loading");

  useEffect(() => {
    let alive = true;
    api
      .evals()
      .then((d) => {
        if (alive && d.runs?.length) {
          setData(d);
          setSource("live");
        } else throw new Error("empty");
      })
      .catch(() => {
        if (!alive) return;
        setData(snapshot as unknown as EvalsResponse);
        setSource("snapshot");
      });
    return () => {
      alive = false;
    };
  }, []);

  const datasets = useMemo(() => (data ? datasetsIn(data.runs) : []), [data]);
  const [picked, setPicked] = useState<string | null>(null);
  const dataset = picked && datasets.includes(picked) ? picked : (datasets[0] ?? "");
  const models = useMemo(() => (data ? latestByModel(data.runs, dataset) : []), [data, dataset]);
  const recipesRun = useMemo(() => data?.runs.slice().reverse().find((r) => r.recipes), [data]);
  const best = useMemo(() => models.slice().sort((a, b) => (b.vision?.f1 ?? 0) - (a.vision?.f1 ?? 0))[0], [models]);
  const synthetic = dataset === "synthetic";
  const mock = models.some((m) => m.mode === "mock");
  const maxLatency = Math.max(1, ...models.map((m) => m.vision?.latency_ms.p95 ?? 0));

  if (source === "loading") {
    return (
      <div className="mt-10 grid gap-4" aria-busy="true" aria-label={t.loading}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="skeleton h-32 rounded-[var(--radius-lg)]" />
          ))}
        </div>
        <div className="skeleton h-72 rounded-[var(--radius-xl)]" />
      </div>
    );
  }

  if (!models.length || !best?.vision) {
    return (
      <div className="mt-10 rounded-[var(--radius-xl)] border border-dashed border-line-strong p-10 text-center">
        <Terminal className="mx-auto size-8 text-muted" aria-hidden />
        <p className="mt-3 font-display text-2xl font-semibold">{t.emptyTitle}</p>
        <p className="mt-2 text-ink-soft">
          {t.emptyBodyA}<code className="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-sm">make eval</code>{t.emptyBodyB}
        </p>
      </div>
    );
  }

  const rec = recipesRun?.recipes;
  const bv = best.vision;
  const info = (t.datasets as Record<string, { name: string; body: string } | undefined>)[dataset];
  const failed = models.reduce((n, m) => n + (m.vision?.errors ?? 0), 0);
  const lastDate = models.reduce((d, m) => (m.date > d ? m.date : d), best.date);

  return (
    <div className="mt-8">
      <div className="flex flex-wrap gap-2 text-xs font-semibold">
        <span className={cn("inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5", source === "live" ? "border-basil/40 bg-basil-soft text-basil-ink" : "border-line bg-surface text-ink-soft")}>
          {source === "live" ? <Database className="size-3.5" aria-hidden /> : <CloudOff className="size-3.5" aria-hidden />}
          {source === "live" ? t.live : t.snapshot}
        </span>
        <span className="inline-flex items-center rounded-full border border-line bg-surface px-3 py-1.5 text-ink-soft">
          {fmt(t.lastRun, { date: new Date(lastDate).toLocaleDateString(tag, { dateStyle: "medium" }) })}
        </span>
      </div>

      {datasets.length > 1 && (
        <div role="tablist" aria-label={t.datasetsLabel} className="mt-6 inline-flex flex-wrap gap-1 rounded-full border border-line bg-surface p-1">
          {datasets.map((d) => (
            <button
              key={d}
              role="tab"
              type="button"
              aria-selected={d === dataset}
              onClick={() => setPicked(d)}
              className={cn(
                "rounded-full px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
                d === dataset ? "bg-ink text-bg" : "text-ink-soft hover:bg-surface-2",
              )}
            >
              {(t.datasets as Record<string, { name: string } | undefined>)[d]?.name ?? d}
            </button>
          ))}
        </div>
      )}

      {info && (
        <div className="mt-4 rounded-2xl border border-line bg-surface p-4 text-sm text-ink-soft">
          <p>{info.body}</p>
          {(failed > 0 || bv.oov_per_image != null) && (
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {failed > 0 && <li>{fmt(t.failedNote, { n: failed })}</li>}
              {bv.oov_per_image != null && bv.vocabulary_size != null && (
                <li>{fmt(t.oovNote, { oov: bv.oov_per_image, vocab: bv.vocabulary_size })}</li>
              )}
            </ul>
          )}
          {dataset === "openimages" && (
            <a href={OPEN_IMAGES_URL} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 font-semibold text-primary underline-offset-4 hover:underline">
              {t.sourceLink}
              <ExternalLink className="size-3.5" aria-hidden />
            </a>
          )}
        </div>
      )}

      {(synthetic || mock) && (
        <p className="mt-4 flex items-start gap-2.5 rounded-2xl border border-saffron/50 bg-saffron-soft/60 p-4 text-sm text-ink-soft">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-saffron-ink" aria-hidden />
          <span>
            {mock ? t.mockWarning : t.syntheticWarning}
            {t.realPhotos}<code className="font-mono">evals/dataset/photos</code>.
          </span>
        </p>
      )}

      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label={t.bestF1} value={bv.f1.toFixed(2)} sub={best.vision_model} tone="basil" />
        <Stat label={t.recall} value={`${Math.round(bv.recall * 100)}%`} sub={fmt(t.recallSub, { n: bv.images })} />
        <Stat label={t.p50} value={formatMs(bv.latency_ms.p50)} sub={fmt(t.p50Sub, { p95: formatMs(bv.latency_ms.p95) })} />
        {rec ? (
          <Stat
            label={t.missingOk}
            value={`${rec.missing_consistent_pct.before ?? 0}→${rec.missing_consistent_pct.after ?? 0}%`}
            sub={t.beforeAfter}
            tone="primary"
          />
        ) : (
          <Stat label={t.recipesStat} value="—" sub={t.noRecipeEval} />
        )}
      </div>

      <div className="mt-6 grid items-start gap-6 lg:grid-cols-[1.35fr_1fr]">
        <section className="rounded-[var(--radius-xl)] border border-line bg-surface p-6" aria-labelledby="chart-vision">
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 id="chart-vision" className="font-sans text-lg font-semibold tracking-normal">
              {t.chartVision}
            </h2>
            <Legend />
          </div>
          <div className="mt-6 grid gap-7">
            {models.map((m) => (
              <div key={`${m.vision_model}-${m.mode}`}>
                <p className="font-mono text-sm font-semibold">
                  {m.vision_model}
                  {m.mode === "mock" && <span className="ml-2 text-xs font-normal text-muted">(mock)</span>}
                </p>
                <div className="mt-2.5 grid gap-[2px] border-l border-line-strong">
                  {SERIES.map((s) => (
                    <Bar
                      key={s.key}
                      value={m.vision![s.key]}
                      max={1}
                      color={s.color}
                      label={`${m.vision_model} · ${t.series[s.key]}: ${m.vision![s.key].toFixed(3)}`}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
          <div className="mt-2 flex justify-between pl-px pr-15 font-mono text-[0.68rem] text-muted" aria-hidden>
            <span>0</span>
            <span>0.5</span>
            <span>1.0</span>
          </div>
        </section>

        <div className="grid gap-6">
          <section className="rounded-[var(--radius-xl)] border border-line bg-surface p-6" aria-labelledby="chart-latency">
            <h2 id="chart-latency" className="font-sans text-lg font-semibold tracking-normal">
              {t.latencyTitle}
            </h2>
            <p className="mt-1 text-sm text-muted">{t.latencySub}</p>
            <div className="mt-5 grid gap-5">
              {models.map((m) => {
                const p50 = m.vision!.latency_ms.p50 ?? 0;
                const p95 = m.vision!.latency_ms.p95 ?? 0;
                return (
                  <div key={m.vision_model + m.mode}>
                    <div className="flex justify-between font-mono text-xs">
                      <span className="font-semibold">{m.vision_model}</span>
                      <span className="text-ink-soft">
                        {formatMs(p50)} · {m.vision!.tokens_per_second ?? "—"} tok/s
                      </span>
                    </div>
                    <div className="relative mt-2 h-3.5" role="img" aria-label={`${m.vision_model}: p50 ${formatMs(p50)}, p95 ${formatMs(p95)}`}>
                      <div className="absolute inset-y-0 left-0 rounded-r-[4px] bg-viz-1" style={{ width: `${(p50 / maxLatency) * 100}%` }} />
                      <div className="absolute -inset-y-1 w-0.5 rounded bg-ink" style={{ left: `${(p95 / maxLatency) * 100}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {rec && (
            <section className="rounded-[var(--radius-xl)] border border-line bg-surface p-6" aria-labelledby="chart-recipes">
              <h2 id="chart-recipes" className="font-sans text-lg font-semibold tracking-normal">
                {t.validationTitle}
              </h2>
              <p className="mt-1 text-sm text-muted">
                {fmt(t.validationSub, { n: rec.recipes_generated, model: recipesRun!.text_model, cases: rec.cases })}
              </p>
              <div className="mt-5 grid gap-6">
                <Dumbbell label={t.missingCorrect} before={rec.missing_consistent_pct.before} after={rec.missing_consistent_pct.after} />
                <Dumbbell label={t.respects} before={rec.respects_prefs_pct.before} after={rec.respects_prefs_pct.after} />
              </div>
              <p className="mt-5 flex items-center gap-4 text-xs text-muted">
                <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-muted" /> {t.raw}</span>
                <span className="inline-flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-basil" /> {t.validated}</span>
              </p>
            </section>
          )}
        </div>
      </div>

      <section className="mt-6 overflow-hidden rounded-[var(--radius-xl)] border border-line bg-surface" aria-labelledby="tbl-models">
        <h2 id="tbl-models" className="px-6 pt-6 font-sans text-lg font-semibold tracking-normal">
          {t.tableTitle}
        </h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="border-y border-line bg-surface-2 text-xs uppercase tracking-wider text-muted">
              <tr>
                <th scope="col" className="px-6 py-3 font-semibold">{t.cols.model}</th>
                <th scope="col" className="px-3 py-3 text-right font-semibold">{t.cols.photos}</th>
                <th scope="col" className="px-3 py-3 text-right font-semibold">{t.cols.precision}</th>
                <th scope="col" className="px-3 py-3 text-right font-semibold">{t.cols.recall}</th>
                <th scope="col" className="px-3 py-3 text-right font-semibold">F1</th>
                <th scope="col" className="px-3 py-3 text-right font-semibold">p50</th>
                <th scope="col" className="px-3 py-3 text-right font-semibold">p95</th>
                <th scope="col" className="px-6 py-3 text-right font-semibold">tok/s</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line font-mono tabular-nums">
              {models.map((m) => (
                <tr key={m.vision_model + m.mode} className="hover:bg-surface-2/60">
                  <th scope="row" className="px-6 py-3 font-semibold">{m.vision_model}</th>
                  <td className="px-3 py-3 text-right">
                    {m.vision!.errors ? fmt(t.scored, { n: m.vision!.images, total: m.vision!.images + m.vision!.errors }) : m.vision!.images}
                  </td>
                  <td className="px-3 py-3 text-right">{m.vision!.precision.toFixed(3)}</td>
                  <td className="px-3 py-3 text-right">{m.vision!.recall.toFixed(3)}</td>
                  <td className="px-3 py-3 text-right font-semibold">{m.vision!.f1.toFixed(3)}</td>
                  <td className="px-3 py-3 text-right">{formatMs(m.vision!.latency_ms.p50)}</td>
                  <td className="px-3 py-3 text-right">{formatMs(m.vision!.latency_ms.p95)}</td>
                  <td className="px-6 py-3 text-right">{m.vision!.tokens_per_second ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mt-6 overflow-hidden rounded-[var(--radius-xl)] border border-line bg-surface" aria-labelledby="tbl-images">
        <h2 id="tbl-images" className="px-6 pt-6 font-sans text-lg font-semibold tracking-normal">
          {t.detailTitle} · <span className="font-mono text-base">{best.vision_model}</span>
        </h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="border-y border-line bg-surface-2 text-xs uppercase tracking-wider text-muted">
              <tr>
                <th scope="col" className="px-6 py-3 font-semibold">{t.cols.photo}</th>
                <th scope="col" className="px-3 py-3 text-right font-semibold">F1</th>
                <th scope="col" className="px-3 py-3 font-semibold">{t.cols.fp}</th>
                <th scope="col" className="px-6 py-3 font-semibold">{t.cols.fn}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {bv.per_image.map((row) => (
                <tr key={row.image}>
                  <th scope="row" className="px-6 py-3 font-mono text-xs font-semibold">{row.image}</th>
                  <td className="px-3 py-3 text-right font-mono tabular-nums">{row.error ? t.error : row.f1?.toFixed(2)}</td>
                  <td className="px-3 py-3">
                    <Chips items={row.false_positives} tone="primary" />
                  </td>
                  <td className="px-6 py-3">
                    <Chips items={row.false_negatives} tone="saffron" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Chips({ items, tone }: { items?: string[]; tone: "primary" | "saffron" }) {
  if (!items?.length) return <span className="text-muted">—</span>;
  return (
    <span className="flex flex-wrap gap-1">
      {items.map((i) => (
        <span key={i} className={cn("rounded-full px-2 py-0.5 text-xs font-medium", tone === "primary" ? "bg-primary-soft text-primary-soft-ink" : "bg-saffron-soft text-saffron-ink")}>
          {i}
        </span>
      ))}
    </span>
  );
}
