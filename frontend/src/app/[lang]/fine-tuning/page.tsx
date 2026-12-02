import type { Metadata } from "next";
import { FinetuneView } from "@/components/finetune/finetune-view";
import { getDictionary } from "@/i18n";

export async function generateMetadata({ params }: PageProps<"/[lang]/fine-tuning">): Promise<Metadata> {
  const t = (await getDictionary((await params).lang)).finetune;
  return { title: t.metaTitle, description: t.metaDescription };
}

export default async function FinetunePage({ params }: PageProps<"/[lang]/fine-tuning">) {
  const t = (await getDictionary((await params).lang)).finetune;
  return (
    <div className="mx-auto max-w-6xl px-4 pt-10 sm:px-6 sm:pt-14">
      <header className="max-w-3xl">
        <p className="eyebrow">{t.eyebrow}</p>
        <h1 className="mt-3 text-5xl font-semibold sm:text-6xl">{t.title}</h1>
        <p className="mt-4 text-lg leading-relaxed text-ink-soft">{t.lead}</p>
      </header>
      <FinetuneView />
    </div>
  );
}
