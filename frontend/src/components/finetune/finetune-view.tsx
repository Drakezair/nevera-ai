"use client";

import { Check, ExternalLink, Minus, X } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useMemo, useState } from "react";
import data from "@/data/finetune-compare.json";
import { Segmented } from "@/components/ui/segmented";
import { useI18n } from "@/i18n/client";
import { fmt } from "@/i18n/config";
import { cn } from "@/lib/utils";

type Side = (typeof data.photos)[number]["before"];
type Photo = (typeof data.photos)[number];
type Filter = "better" | "worse" | "all";

const { base, tuned, tally } = data;

function useNum() {
  const { tag } = useI18n();
  return (n: number, digits = 3) => n.toLocaleString(tag, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function MetricCard({ label, sub, before, after, unit = "", better = "up" }: {
  label: string;
  sub: string;
  before: number;
  after: number;
  unit?: string;
  better?: "up" | "down";
}) {
  const { t } = useI18n();
  const num = useNum();
  const isTime = unit === "s";
  const delta = isTime ? after - before : (after - before) * 100;
  const good = better === "up" ? delta > 0 : delta < 0;
  const show = (n: number) => (isTime ? `${num(n, 1)} s` : num(n));
  return (
    <div className="rounded-[var(--radius-lg)] border border-line bg-surface p-5">
      <p className="eyebrow">{label}</p>
      <p className="mt-3 flex items-baseline gap-2 font-mono tabular-nums">
        <span className="text-lg text-muted line-through decoration-line-strong">{show(before)}</span>
        <span aria-hidden className="text-muted">→</span>
        <span className="font-display text-4xl font-semibold text-ink">{show(after)}</span>
      </p>
      <p className={cn("mt-1 font-mono text-sm font-semibold tabular-nums", good ? "text-basil-ink" : "text-danger")}>
        {delta > 0 ? "+" : "−"}
        {isTime ? `${num(Math.abs(delta), 1)} s` : fmt(t.finetune.points, { n: num(Math.abs(delta), 1) })}
      </p>
      <p className="mt-2 text-sm text-muted">{sub}</p>
    </div>
  );
}

function PairBar({ label, before, after, max }: { label: string; before: number; after: number; max: number }) {
  const { t } = useI18n();
  const rows = [
    { name: t.finetune.beforeLabel, value: before, cls: "bg-line-strong" },
    { name: t.finetune.afterLabel, value: after, cls: "bg-basil" },
  ];
  return (
    <div>
      <p className="font-semibold">{label}</p>
      <div className="mt-3 grid gap-2">
        {rows.map((r) => (
          <div key={r.name} className="group flex items-center gap-3" tabIndex={0} aria-label={`${label} · ${r.name}: ${r.value}`}>
            <span className="w-14 shrink-0 text-sm text-muted">{r.name}</span>
            <div className="h-4 flex-1">
              <div className={cn("h-full rounded-r-[4px] transition-[filter] group-hover:brightness-110", r.cls)} style={{ width: `${(r.value / max) * 100}%` }} />
            </div>
            <span className="w-10 text-right font-mono text-sm tabular-nums">{r.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function Outcomes() {
  const { t } = useI18n();
  const total = tally.better + tally.same + tally.worse;
  const parts = [
    { key: "better", n: tally.better, cls: "bg-basil", label: t.finetune.better },
    { key: "same", n: tally.same, cls: "bg-line-strong", label: t.finetune.same },
    { key: "worse", n: tally.worse, cls: "bg-danger", label: t.finetune.worse },
  ];
  return (
    <div>
      <div className="flex h-8 gap-[2px] overflow-hidden rounded-[6px]" role="img" aria-label={parts.map((p) => `${p.label}: ${p.n}`).join(", ")}>
        {parts.map((p) => (
          <div key={p.key} className={cn("group relative h-full first:rounded-l-[6px] last:rounded-r-[6px]", p.cls)} style={{ width: `${(p.n / total) * 100}%` }} title={`${p.label}: ${p.n}`} />
        ))}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm" aria-hidden>
        {parts.map((p) => (
          <li key={p.key} className="inline-flex items-center gap-2 text-ink-soft">
            <span className={cn("size-3 rounded-[3px]", p.cls)} />
            {p.label} <span className="font-mono font-semibold tabular-nums text-ink">{p.n}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function LossChart() {
  const { t } = useI18n();
  const num = useNum();
  const W = 640, H = 240, L = 44, R = 12, T = 12, B = 34;
  const steps = data.training.steps;
  const maxY = Math.ceil(Math.max(...data.loss.train.map((p) => p[1]), ...data.loss.val.map((p) => p[1])) * 10) / 10;
  const x = (s: number) => L + (s / steps) * (W - L - R);
  const y = (v: number) => T + (1 - v / maxY) * (H - T - B);
  const path = (pts: number[][]) => pts.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
  const ticks = [0, maxY / 2, maxY];
  const [hover, setHover] = useState<number | null>(null);
  const v = hover == null ? null : data.loss.val[hover];
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={fmt(t.finetune.lossAria, { start: data.training.val_loss_start, best: data.training.val_loss_best })}>
        {ticks.map((tk) => (
          <g key={tk}>
            <line x1={L} x2={W - R} y1={y(tk)} y2={y(tk)} className="stroke-line" strokeWidth={1} />
            <text x={L - 8} y={y(tk) + 4} textAnchor="end" className="fill-muted font-mono text-[11px]">{num(tk, 1)}</text>
          </g>
        ))}
        {[0, steps].map((s) => (
          <text key={s} x={x(s)} y={H - 12} textAnchor="middle" className="fill-muted font-mono text-[11px]">{s}</text>
        ))}
        <text x={x(steps / 2)} y={H - 12} textAnchor="middle" className="fill-muted text-[11px]">{t.finetune.lossStep}</text>
        <path d={path(data.loss.train)} fill="none" stroke="var(--viz-1)" strokeWidth={1.5} strokeOpacity={0.75} />
        <path d={path(data.loss.val)} fill="none" stroke="var(--viz-2)" strokeWidth={2} />
        {data.loss.val.map((p, i) => (
          <g key={p[0]} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(i)} onBlur={() => setHover(null)} tabIndex={0} aria-label={`${t.finetune.lossStep} ${p[0]}: ${p[1]}`}>
            <circle cx={x(p[0])} cy={y(p[1])} r={14} fill="transparent" />
            <circle cx={x(p[0])} cy={y(p[1])} r={hover === i ? 6 : 4.5} fill="var(--viz-2)" stroke="var(--surface)" strokeWidth={2} />
          </g>
        ))}
        {v && (
          <g pointerEvents="none">
            <rect x={Math.min(x(v[0]) - 52, W - R - 104)} y={y(v[1]) - 42} width={104} height={28} rx={6} className="fill-ink" />
            <text x={Math.min(x(v[0]), W - R - 52)} y={y(v[1]) - 24} textAnchor="middle" className="fill-bg font-mono text-[11px]">
              {t.finetune.lossStep} {v[0]} · {num(v[1], 3)}
            </text>
          </g>
        )}
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-5 text-sm text-ink-soft">
        <span className="inline-flex items-center gap-2"><span className="h-0.5 w-5 bg-viz-1" aria-hidden />{t.finetune.lossTrain}</span>
        <span className="inline-flex items-center gap-2"><span className="size-2.5 rounded-full bg-viz-2" aria-hidden />{t.finetune.lossVal}</span>
      </figcaption>
    </figure>
  );
}

type ChipKind = "ok" | "wrong" | "missed" | "unscored";

function Chip({ name, kind }: { name: string; kind: ChipKind }) {
  const { t } = useI18n();
  const Icon = kind === "ok" ? Check : kind === "wrong" ? X : kind === "missed" ? Minus : null;
  return (
    <li
      title={t.finetune.chip[kind]}
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[0.8rem] leading-none",
        kind === "ok" && "border-transparent bg-basil-soft text-basil-ink",
        kind === "wrong" && "border-danger/60 text-danger",
        kind === "missed" && "border-dashed border-line-strong text-muted",
        kind === "unscored" && "border-transparent bg-surface-2 text-muted",
      )}
    >
      {Icon && <Icon className="size-3.5" aria-hidden />}
      <span className={cn(kind === "missed" && "line-through decoration-line-strong")}>{name}</span>
      <span className="sr-only">({t.finetune.chip[kind]})</span>
    </li>
  );
}

function chips(side: Side, or: string): { name: string; kind: ChipKind }[] {
  const wrong = new Set(side.false_positives);
  const unscored = new Set(side.not_scored);
  return [
    ...side.predicted.map((name) => ({ name, kind: (wrong.has(name) ? "wrong" : unscored.has(name) ? "unscored" : "ok") as ChipKind })),
    ...side.false_negatives.map((name) => ({ name: name.split("|").join(or), kind: "missed" as ChipKind })),
  ];
}

function SideColumn({ label, model, side, tone }: { label: string; model: string; side: Side; tone: "before" | "after" }) {
  const { t } = useI18n();
  const num = useNum();
  const list = chips(side, t.finetune.or);
  return (
    <div className={cn("rounded-[var(--radius)] p-3", tone === "after" ? "bg-basil-soft/40" : "bg-surface-2/60")}>
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-sm font-semibold">
          {label} <span className="font-mono text-[0.72rem] font-normal text-muted">{model}</span>
        </p>
        <p className="font-mono text-xs tabular-nums text-muted">F1 {num(side.f1 ?? 0, 2)}</p>
      </div>
      {list.length ? (
        <ul className="mt-2 flex flex-wrap gap-1.5">{list.map((c) => <Chip key={`${c.kind}-${c.name}`} {...c} />)}</ul>
      ) : (
        <p className="mt-2 text-sm text-muted">{t.finetune.nothing}</p>
      )}
    </div>
  );
}

function PhotoCard({ p }: { p: Photo }) {
  const { t } = useI18n();
  return (
    <article className="overflow-hidden rounded-[var(--radius-lg)] border border-line bg-surface">
      <div className="relative bg-surface-2">
        <Image src={`/compare/${p.id}.webp`} alt={p.title || p.id} width={p.w} height={p.h} className="h-56 w-full object-cover" sizes="(min-width: 1024px) 33vw, (min-width: 640px) 50vw, 100vw" />
        <span
          className={cn(
            "absolute left-3 top-3 rounded-full px-2.5 py-1 text-xs font-semibold",
            p.outcome === "better" ? "bg-basil text-bg" : "bg-danger text-bg",
          )}
        >
          {p.outcome === "better" ? t.finetune.better : t.finetune.worse}
        </span>
      </div>
      <div className="grid gap-3 p-4">
        <div>
          <p className="eyebrow">{t.finetune.expected}</p>
          <p className="mt-1 text-sm font-medium">{p.expected.map((e) => e.split("|").join(t.finetune.or)).join(" · ")}</p>
        </div>
        <SideColumn label={t.finetune.beforeLabel} model={base.model} side={p.before} tone="before" />
        <SideColumn label={t.finetune.afterLabel} model={tuned.model} side={p.after} tone="after" />
        <p className="text-[0.72rem] leading-snug text-muted">
          <a href={p.source_url} target="_blank" rel="noreferrer" className="underline decoration-line-strong underline-offset-2 hover:text-ink">
            {fmt(t.finetune.photoBy, { title: p.title, author: p.author })}
          </a>{" "}
          ·{" "}
          <a href={p.license_url} target="_blank" rel="noreferrer" className="underline decoration-line-strong underline-offset-2 hover:text-ink">
            {t.finetune.license}
          </a>
        </p>
      </div>
    </article>
  );
}

function ChipLegend() {
  const { t } = useI18n();
  const items: { name: string; kind: ChipKind }[] = [
    { name: t.finetune.chip.ok, kind: "ok" },
    { name: t.finetune.chip.wrong, kind: "wrong" },
    { name: t.finetune.chip.missed, kind: "missed" },
    { name: t.finetune.chip.unscored, kind: "unscored" },
  ];
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t.ui.legend}>
      {items.map((c) => <Chip key={c.kind} {...c} />)}
    </ul>
  );
}

export function FinetuneView() {
  const { t: dict, href } = useI18n();
  const t = dict.finetune;
  const num = useNum();
  const [filter, setFilter] = useState<Filter>("better");
  const photos = useMemo(() => data.photos.filter((p) => filter === "all" || p.outcome === filter), [filter]);
  const tr = data.training;
  const teacher = data.teacher;

  return (
    <>
      <section className="mt-12" aria-labelledby="ft-stats">
        <h2 id="ft-stats" className="sr-only">{t.statsTitle}</h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard label={t.recall} sub={t.recallSub} before={base.recall} after={tuned.recall} />
          <MetricCard label={t.precision} sub={t.precisionSub} before={base.precision} after={tuned.precision} />
          <MetricCard label={t.f1} sub={t.f1Sub} before={base.f1} after={tuned.f1} />
          <MetricCard label={t.latency} sub={t.latencySub} before={base.p50_ms / 1000} after={tuned.p50_ms / 1000} unit="s" better="down" />
        </div>
      </section>

      <section className="mt-6 grid gap-4 lg:grid-cols-2">
        <div className="rounded-[var(--radius-lg)] border border-line bg-surface p-6">
          <h2 className="font-sans text-lg font-semibold tracking-normal">{t.foundTitle}</h2>
          <p className="mt-1 text-sm text-muted">{fmt(t.foundSub, { total: base.expected })}</p>
          <div className="mt-5 grid gap-6">
            <PairBar label={t.found} before={base.found} after={tuned.found} max={base.expected} />
            <PairBar label={`${t.invented} · ${t.inventedSub}`} before={base.false_positives} after={tuned.false_positives} max={base.expected} />
          </div>
        </div>
        <div className="rounded-[var(--radius-lg)] border border-line bg-surface p-6">
          <h2 className="font-sans text-lg font-semibold tracking-normal">{t.outcomesTitle}</h2>
          <p className="mt-1 text-sm text-muted">{fmt(t.outcomesSub, { n: base.images })}</p>
          <div className="mt-6">
            <Outcomes />
          </div>
          <p className="mt-6 text-[0.95rem] leading-relaxed text-ink-soft">{t.outcomesNote}</p>
        </div>
      </section>

      <section className="mt-16" aria-labelledby="ft-gallery">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-2xl">
            <h2 id="ft-gallery" className="text-3xl font-semibold sm:text-4xl">{t.galleryTitle}</h2>
            <p className="mt-2 text-ink-soft">{t.gallerySub}</p>
          </div>
          <Segmented<Filter>
            value={filter}
            onChange={setFilter}
            label={t.filterLabel}
            options={[
              { value: "better", label: `${t.filters.better} · ${tally.better}` },
              { value: "worse", label: `${t.filters.worse} · ${tally.worse}` },
              { value: "all", label: `${t.filters.all} · ${data.photos.length}` },
            ]}
          />
        </div>
        <div className="mt-5">
          <ChipLegend />
        </div>
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {photos.map((p) => <PhotoCard key={p.id} p={p} />)}
        </div>
      </section>

      <section className="mt-16" aria-labelledby="ft-how">
        <h2 id="ft-how" className="text-3xl font-semibold sm:text-4xl">{t.howTitle}</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {t.steps.map((s, i) => (
            <article key={s.title} className="rounded-[var(--radius-lg)] border border-line bg-surface p-6">
              <h3 className="font-sans text-lg font-semibold tracking-normal">{s.title}</h3>
              <p className="mt-2 text-[0.95rem] leading-relaxed text-ink-soft">
                {fmt(s.body, [
                  { n: tr.train + tr.val },
                  { added: teacher.train.added_missed + teacher.validation.added_missed, removed: teacher.train.removed_hallucination + teacher.validation.removed_hallucination },
                  { params: num(tr.trainable_params / 1e6, 1), minutes: Math.round(tr.minutes) },
                ][i])}
              </p>
            </article>
          ))}
        </div>
        <div className="mt-4 rounded-[var(--radius-lg)] border border-line bg-surface p-6">
          <h3 className="font-sans text-lg font-semibold tracking-normal">{t.lossTitle}</h3>
          <p className="mt-1 text-sm text-muted">
            {fmt(t.lossSub, { start: num(tr.val_loss_start), best: num(tr.val_loss_best), steps: tr.steps })}
          </p>
          <div className="mt-4">
            <LossChart />
          </div>
        </div>
      </section>

      <section className="mt-16 grid gap-4 lg:grid-cols-2">
        <div className="rounded-[var(--radius-lg)] border border-line bg-surface p-6">
          <h2 className="font-sans text-lg font-semibold tracking-normal">{t.caveatsTitle}</h2>
          <ul className="mt-3 grid list-disc gap-2 pl-5 text-[0.95rem] leading-relaxed text-ink-soft">
            {t.caveats.map((c) => (
              <li key={c}>{fmt(c, { before: num(base.oov_per_image ?? 0, 2), after: num(tuned.oov_per_image ?? 0, 2) })}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-[var(--radius-lg)] border border-line bg-surface p-6">
          <h2 className="font-sans text-lg font-semibold tracking-normal">{t.linksTitle}</h2>
          <ul className="mt-3 grid gap-2">
            {(["dataset", "adapter", "gguf", "notebook"] as const).map((k) => (
              <li key={k}>
                <a href={data.links[k]} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 font-medium text-primary hover:underline">
                  {t.links[k]} <ExternalLink className="size-3.5" aria-hidden />
                </a>
              </li>
            ))}
            <li>
              <Link href={href("/evals")} className="inline-flex items-center gap-2 font-medium text-primary hover:underline">
                {t.evalsLink} →
              </Link>
            </li>
          </ul>
        </div>
      </section>
    </>
  );
}
