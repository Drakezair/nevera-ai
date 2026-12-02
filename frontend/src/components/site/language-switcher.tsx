"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useI18n } from "@/i18n/client";
import { LOCALE_COOKIE, LOCALES, LOCALE_NAMES, switchLocalePath } from "@/i18n/config";
import { cn } from "@/lib/utils";

export function LanguageSwitcher({ className }: { className?: string }) {
  const { lang, t } = useI18n();
  const pathname = usePathname() || `/${lang}`;
  return (
    <div role="group" aria-label={t.nav.language} className={cn("flex items-center rounded-full border border-line bg-surface/80 p-0.5", className)}>
      {LOCALES.map((l) => {
        const active = l === lang;
        return (
          <Link
            key={l}
            href={switchLocalePath(pathname, l)}
            hrefLang={l}
            lang={l}
            aria-current={active ? "true" : undefined}
            aria-label={LOCALE_NAMES[l]}
            title={LOCALE_NAMES[l]}
            onClick={() => {
              document.cookie = `${LOCALE_COOKIE}=${l}; path=/; max-age=31536000; samesite=lax`;
            }}
            className={cn(
              "grid h-7 min-w-9 place-items-center rounded-full px-2 font-mono text-[0.72rem] font-semibold uppercase transition-colors",
              active ? "bg-ink text-bg" : "text-muted hover:text-ink",
            )}
          >
            {l}
          </Link>
        );
      })}
    </div>
  );
}
