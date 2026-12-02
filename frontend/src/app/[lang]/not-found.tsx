"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n/client";

export default function NotFound() {
  const { t, href } = useI18n();
  const n = t.notFound;
  return (
    <div className="mx-auto flex max-w-xl flex-col items-center px-4 py-24 text-center">
      <svg viewBox="0 0 200 160" className="w-52" aria-hidden>
        <rect x="50" y="10" width="100" height="140" rx="16" fill="var(--surface)" stroke="var(--line-strong)" strokeWidth="2" />
        <rect x="60" y="20" width="80" height="120" rx="10" fill="var(--bg-subtle)" />
        <path d="M60 62h80M60 100h80" stroke="var(--line-strong)" strokeWidth="3" />
        <circle cx="86" cy="44" r="3" fill="var(--ink-soft)" />
        <circle cx="114" cy="44" r="3" fill="var(--ink-soft)" />
        <path d="M88 82q12-8 24 0" stroke="var(--ink-soft)" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        <path d="M150 40l18-10M150 52h22" stroke="var(--saffron)" strokeWidth="3" strokeLinecap="round" />
      </svg>
      <p className="eyebrow mt-6">{n.eyebrow}</p>
      <h1 className="mt-2 text-4xl font-semibold sm:text-5xl">{n.title}</h1>
      <p className="mt-3 text-ink-soft">{n.body}</p>
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <Button asChild>
          <Link href={href("/")}>
            <ArrowLeft aria-hidden /> {n.home}
          </Link>
        </Button>
        <Button asChild variant="outline">
          <Link href={href("/app")}>{n.app}</Link>
        </Button>
      </div>
    </div>
  );
}
