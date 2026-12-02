"use client";

import Link from "next/link";
import { RotateCcw } from "lucide-react";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n/client";

export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  const { t, href } = useI18n();
  useEffect(() => {
    console.error(error);
  }, [error]);
  const digest = error instanceof Error && "digest" in error ? String((error as Error & { digest?: string }).digest ?? "") : "";

  return (
    <div className="mx-auto flex max-w-xl flex-col items-center px-4 py-24 text-center">
      <span className="grid size-16 place-items-center rounded-3xl bg-primary-soft font-display text-3xl text-primary-soft-ink" aria-hidden>
        ¡Ups!
      </span>
      <h1 className="mt-6 text-4xl font-semibold">{t.error.title}</h1>
      <p className="mt-3 text-ink-soft">{t.error.body}</p>
      {digest && <p className="mt-2 font-mono text-xs text-muted">Ref: {digest}</p>}
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <Button onClick={() => retry()}>
          <RotateCcw aria-hidden /> {t.error.retry}
        </Button>
        <Button asChild variant="outline">
          <Link href={href("/")}>{t.error.home}</Link>
        </Button>
      </div>
    </div>
  );
}
