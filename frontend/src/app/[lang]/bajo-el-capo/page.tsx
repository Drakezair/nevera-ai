import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Braces, Gauge, Layers, Play, ShieldCheck, Waypoints } from "lucide-react";
import { ArchitectureDiagram } from "@/components/under-hood/architecture-diagram";
import { LastMetricsPanel } from "@/components/under-hood/last-metrics";
import { Button } from "@/components/ui/button";
import { getDictionary, resolveLocale } from "@/i18n";
import { SITE } from "@/lib/utils";

export async function generateMetadata({ params }: PageProps<"/[lang]/bajo-el-capo">): Promise<Metadata> {
  const t = (await getDictionary((await params).lang)).hood;
  return { title: t.metaTitle, description: t.metaDescription };
}

const ICONS = [Braces, ShieldCheck, Layers, Play, Waypoints, Gauge];

const snippet = (prompt: string) => `POST /api/chat
{
  "model": "qwen3-vl:4b-instruct",
  "stream": false,
  "keep_alive": "30m",
  "options": { "temperature": 0.1 },
  "format": VisionLLM.model_json_schema(),
  "messages": [
    { "role": "user", "content": "${prompt}",
      "images": ["<jpeg 768px, base64>"] }
  ]
}`;

export default async function UnderTheHood({ params }: PageProps<"/[lang]/bajo-el-capo">) {
  const lang = resolveLocale((await params).lang);
  const t = (await getDictionary(lang)).hood;
  return (
    <div className="mx-auto max-w-6xl px-4 pt-10 sm:px-6 sm:pt-14">
      <header className="max-w-3xl">
        <p className="eyebrow">{t.eyebrow}</p>
        <h1 className="mt-3 text-5xl font-semibold sm:text-6xl">{t.title}</h1>
        <p className="mt-4 text-lg leading-relaxed text-ink-soft">
          {t.lead}
        </p>
      </header>

      <section className="mt-12" aria-labelledby="arq">
        <h2 id="arq" className="sr-only">{t.architecture}</h2>
        <ArchitectureDiagram t={t.diagram} />
      </section>

      <section className="mt-16" aria-labelledby="dec">
        <h2 id="dec" className="text-3xl font-semibold sm:text-4xl">{t.decisionsTitle}</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {t.decisions.map((d, i) => {
            const Icon = ICONS[i] ?? Braces;
            return (
            <article key={d.title} className="rounded-[var(--radius-lg)] border border-line bg-surface p-6">
              <Icon className="size-6 text-primary" aria-hidden />
              <h3 className="mt-4 font-sans text-lg font-semibold tracking-normal">{d.title}</h3>
              <p className="mt-2 text-[0.95rem] leading-relaxed text-ink-soft">{d.body}</p>
            </article>
            );
          })}
        </div>
      </section>

      <section className="mt-16 grid gap-8 lg:grid-cols-[1fr_1fr]" aria-labelledby="stack">
        <div>
          <h2 id="stack" className="text-3xl font-semibold">{t.stackTitle}</h2>
          <dl className="mt-6 divide-y divide-line border-y border-line">
            {t.stack.map(([k, v]) => (
              <div key={k} className="grid gap-1 py-4 sm:grid-cols-[7rem_1fr]">
                <dt className="eyebrow pt-0.5">{k}</dt>
                <dd className="text-ink-soft">{v}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div>
          <h2 className="text-3xl font-semibold">{t.requestTitle}</h2>
          <pre className="mt-6 overflow-x-auto rounded-[var(--radius-lg)] border border-line bg-[#1d2520] p-5 font-mono text-[0.8rem] leading-relaxed text-[#f3ede2]">
            <code>{snippet(t.snippetPrompt)}</code>
          </pre>
        </div>
      </section>

      <section className="mt-16 rounded-[var(--radius-xl)] border border-line bg-bg-subtle p-5 sm:p-8" aria-label={t.metricsAria}>
        <LastMetricsPanel />
      </section>

      <section className="mt-16 flex flex-col items-start justify-between gap-6 rounded-[var(--radius-xl)] bg-ink p-8 text-bg sm:flex-row sm:items-center sm:p-10">
        <div>
          <h2 className="text-3xl font-semibold">{t.ctaTitle}</h2>
          <p className="mt-2 max-w-lg text-bg/75">{t.ctaBody}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button asChild size="lg">
            <Link href={`/${lang}/evals`}>
              {t.ctaEvals} <ArrowRight aria-hidden />
            </Link>
          </Button>
          <Button asChild size="lg" variant="outline" className="border-bg/25 bg-transparent text-bg hover:bg-bg/10">
            <a href={SITE.repo} target="_blank" rel="noreferrer">
              {t.ctaCode}
            </a>
          </Button>
        </div>
      </section>
    </div>
  );
}
