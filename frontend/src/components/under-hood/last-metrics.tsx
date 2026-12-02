"use client";

import { useEffect, useState } from "react";
import { useHealth } from "@/components/health-provider";
import { loadLastMetrics, type LastMetrics } from "@/lib/storage";
import { useI18n } from "@/i18n/client";
import { fmt } from "@/i18n/config";
import { formatMs } from "@/lib/utils";

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-4">
      <dt className="eyebrow">{label}</dt>
      <dd className="mt-2 font-display text-3xl font-semibold tabular-nums">{value}</dd>
      {hint && <p className="mt-1 truncate font-mono text-xs text-muted">{hint}</p>}
    </div>
  );
}

export function LastMetricsPanel() {
  const { health, status } = useHealth();
  const { t: dict, tag } = useI18n();
  const t = dict.hood.metrics;
  const [m, setM] = useState<LastMetrics>({});
  // eslint-disable-next-line react-hooks/set-state-in-effect -- reads localStorage after mount
  useEffect(() => setM(loadLastMetrics()), []);

  const a = m.analyze;
  const r = m.recipes;
  const none = !a && !r;

  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-sans text-lg font-semibold tracking-normal">{t.title}</h3>
        <p className="text-xs text-muted">
          {none ? t.none : `${m.demo ? t.demo : ""}${m.at ? new Date(m.at).toLocaleString(tag) : ""}`}
        </p>
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label={t.vision} value={formatMs(a?.latency_ms)} hint={a?.model ?? health?.models.vision} />
        <Stat label={t.recipes} value={formatMs(r?.latency_ms)} hint={r?.model ?? health?.models.text} />
        <Stat
          label={t.tps}
          value={r?.tokens_per_second ? String(r.tokens_per_second) : a?.tokens_per_second ? String(a.tokens_per_second) : "—"}
          hint={t.tpsHint}
        />
        <Stat
          label={t.resize}
          value={a?.timings_ms?.resize != null ? formatMs(a.timings_ms.resize) : "—"}
          hint={fmt(t.resizeHint, { q: a?.timings_ms?.queue_wait != null ? formatMs(a.timings_ms.queue_wait) : "—" })}
        />
      </dl>
      <p className="mt-3 text-xs text-muted">
        {t.state} <span className="font-semibold text-ink-soft">{dict.status.short[status]}</span>
        {health &&
          fmt(t.details, {
            v: health.version,
            redis: health.redis,
            active: health.queue.active,
            max: health.queue.max_concurrent,
            waiting: health.queue.waiting,
          })}
      </p>
    </div>
  );
}
