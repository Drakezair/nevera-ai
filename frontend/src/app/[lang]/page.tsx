import Link from "next/link";
import { ArrowRight, Camera, ChefHat, Cpu, ListChecks, Lock, ScanLine, ShieldCheck, Sparkles } from "lucide-react";
import { HeroIllustration } from "@/components/landing/hero-illustration";
import { Button } from "@/components/ui/button";
import { getDictionary, resolveLocale } from "@/i18n";
import { fmt } from "@/i18n/config";

const STEP_ICONS = [Camera, ScanLine, ChefHat];
const POINT_ICONS = [Lock, ShieldCheck, ListChecks];

export default async function Home({ params }: PageProps<"/[lang]">) {
  const lang = resolveLocale((await params).lang);
  const t = (await getDictionary(lang)).landing;
  const href = (p: string) => `/${lang}${p}`;

  return (
    <>
      <section className="paper relative overflow-hidden border-b border-line">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-16 pt-10 sm:px-6 md:grid-cols-[1.05fr_1fr] md:gap-6 md:pb-24 md:pt-16">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink-soft shadow-sm">
              <Cpu className="size-3.5 text-basil" aria-hidden /> {t.badge}
            </p>
            <h1 className="mt-5 text-[2.6rem] font-semibold leading-[1.02] sm:text-6xl lg:text-[4.4rem]">
              {t.titleA}
              <em className="font-medium text-primary">{t.titleEm}</em>
              {t.titleB}
            </h1>
            <p className="mt-5 max-w-xl text-lg leading-relaxed text-ink-soft">{t.lead}</p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Button asChild size="lg">
                <Link href={href("/app")}>
                  {t.cta} <ArrowRight aria-hidden />
                </Link>
              </Button>
              <Button asChild size="lg" variant="outline">
                <Link href={href("/bajo-el-capo")}>{t.ctaSecondary}</Link>
              </Button>
            </div>
            <dl className="mt-10 grid max-w-md grid-cols-3 gap-4 border-t border-line pt-6">
              {t.stats.map((s) => (
                <div key={s.k}>
                  <dt className="eyebrow">{s.k}</dt>
                  <dd className="mt-1 font-display text-2xl font-semibold">{s.v}</dd>
                </div>
              ))}
            </dl>
          </div>
          <HeroIllustration />
        </div>
      </section>

      <section id="como-funciona" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-20 sm:px-6">
        <div className="max-w-2xl">
          <p className="eyebrow">{t.howEyebrow}</p>
          <h2 className="mt-3 text-4xl font-semibold sm:text-5xl">{t.howTitle}</h2>
        </div>
        <ol className="mt-12 grid gap-5 md:grid-cols-3">
          {t.steps.map((s, i) => {
            const Icon = STEP_ICONS[i];
            return (
              <li
                key={s.title}
                className="group relative overflow-hidden rounded-[var(--radius-lg)] border border-line bg-surface p-6 shadow-sm transition-shadow hover:shadow-md"
              >
                <span className="absolute -right-3 -top-6 font-display text-[7.5rem] font-semibold leading-none text-surface-2 transition-colors group-hover:text-primary-soft" aria-hidden>
                  {i + 1}
                </span>
                <div className="relative">
                  <span className="grid size-12 place-items-center rounded-2xl bg-primary-soft text-primary-soft-ink">
                    <Icon className="size-6" aria-hidden />
                  </span>
                  <p className="eyebrow mt-6">{fmt(t.stepTag, { n: i + 1 })}</p>
                  <h3 className="mt-1.5 text-2xl font-semibold">{s.title}</h3>
                  <p className="mt-2 leading-relaxed text-ink-soft">{s.body}</p>
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      <section className="border-y border-line bg-bg-subtle">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 py-20 sm:px-6 md:grid-cols-[1fr_1.4fr]">
          <div>
            <p className="eyebrow">{t.whyEyebrow}</p>
            <h2 className="mt-3 text-4xl font-semibold">{t.whyTitle}</h2>
            <p className="mt-4 leading-relaxed text-ink-soft">{t.whyBody}</p>
            <Link href={href("/evals")} className="mt-6 inline-flex items-center gap-1.5 font-semibold text-primary hover:underline">
              {t.whyLink} <ArrowRight className="size-4" aria-hidden />
            </Link>
          </div>
          <ul className="grid gap-4">
            {t.points.map((p, i) => {
              const Icon = POINT_ICONS[i];
              return (
                <li key={p.title} className="flex gap-4 rounded-[var(--radius-lg)] border border-line bg-surface p-5">
                  <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-basil-soft text-basil-ink">
                    <Icon className="size-5" aria-hidden />
                  </span>
                  <div>
                    <h3 className="font-sans text-lg font-semibold tracking-normal">{p.title}</h3>
                    <p className="mt-1 text-ink-soft">{p.body}</p>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 pt-20 sm:px-6">
        <div className="relative overflow-hidden rounded-[var(--radius-xl)] bg-ink px-6 py-12 text-bg sm:px-12">
          <Sparkles className="absolute right-8 top-8 size-24 text-bg/5" aria-hidden />
          <h2 className="max-w-xl text-3xl font-semibold sm:text-4xl">{t.finalTitle}</h2>
          <p className="mt-3 max-w-lg text-bg/75">{t.finalBody}</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Button asChild size="lg">
              <Link href={href("/app")}>
                {t.cta} <ArrowRight aria-hidden />
              </Link>
            </Button>
          </div>
        </div>
      </section>
    </>
  );
}
