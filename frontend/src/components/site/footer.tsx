"use client";

import Link from "next/link";
import { Cpu } from "lucide-react";
import { GithubIcon } from "./github-icon";
import { LogoMark } from "./logo";
import { useI18n } from "@/i18n/client";
import { SITE } from "@/lib/utils";

export function Footer() {
  const { t, href } = useI18n();
  const f = t.footer;
  return (
    <footer className="mt-24 border-t border-line bg-bg-subtle">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-[1.5fr_1fr_1fr]">
        <div>
          <div className="flex items-center gap-2.5">
            <LogoMark className="size-7" />
            <span className="font-display text-lg font-semibold">Nevera AI</span>
          </div>
          <p className="mt-3 max-w-sm text-sm text-muted">{f.blurb}</p>
          <p className="mt-4 inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-basil-ink">
            <Cpu className="size-3.5" aria-hidden /> {f.local}
          </p>
        </div>
        <nav aria-label={f.navLabel} className="grid content-start gap-2 text-sm">
          <span className="eyebrow mb-1">{f.product}</span>
          <Link className="text-ink-soft hover:text-ink" href={href("/app")}>{f.tryApp}</Link>
          <Link className="text-ink-soft hover:text-ink" href={`${href("/")}#como-funciona`}>{f.how}</Link>
          <Link className="text-ink-soft hover:text-ink" href={`${href("/app")}?demo=1`}>{f.demo}</Link>
        </nav>
        <nav aria-label={f.project} className="grid content-start gap-2 text-sm">
          <span className="eyebrow mb-1">{f.project}</span>
          <Link className="text-ink-soft hover:text-ink" href={href("/bajo-el-capo")}>{f.underTheHood}</Link>
          <Link className="text-ink-soft hover:text-ink" href={href("/evals")}>{f.evals}</Link>
          <Link className="text-ink-soft hover:text-ink" href={href("/fine-tuning")}>{t.nav.finetune}</Link>
          <a className="inline-flex items-center gap-1.5 text-ink-soft hover:text-ink" href={SITE.repo} target="_blank" rel="noreferrer">
            <GithubIcon className="size-4" /> {f.code}
          </a>
        </nav>
      </div>
    </footer>
  );
}
