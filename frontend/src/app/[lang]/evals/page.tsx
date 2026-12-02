import type { Metadata } from "next";
import { EvalsView } from "@/components/evals/evals-view";
import { getDictionary } from "@/i18n";

export async function generateMetadata({ params }: PageProps<"/[lang]/evals">): Promise<Metadata> {
  const t = (await getDictionary((await params).lang)).evals;
  return { title: t.metaTitle, description: t.metaDescription };
}

export default async function EvalsPage({ params }: PageProps<"/[lang]/evals">) {
  const t = (await getDictionary((await params).lang)).evals;
  return (
    <div className="mx-auto max-w-6xl px-4 pt-10 sm:px-6 sm:pt-14">
      <header className="max-w-3xl">
        <p className="eyebrow">{t.eyebrow}</p>
        <h1 className="mt-3 text-5xl font-semibold sm:text-6xl">{t.title}</h1>
        <p className="mt-4 text-lg leading-relaxed text-ink-soft">
          {t.leadA}
          <code className="rounded bg-surface-2 px-1.5 py-0.5 font-mono text-base">make eval</code>
          {t.leadB}
        </p>
      </header>
      <EvalsView />
    </div>
  );
}
