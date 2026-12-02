"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "./logo";
import { LanguageSwitcher } from "./language-switcher";
import { StatusBadge } from "./status-badge";
import { ThemeToggle } from "@/components/theme-toggle";
import { useI18n } from "@/i18n/client";
import { cn } from "@/lib/utils";

export function Header() {
  const pathname = usePathname();
  const { t, href } = useI18n();
  const nav = [
    { href: href("/app"), label: t.nav.try },
    { href: href("/bajo-el-capo"), label: t.nav.underTheHood },
    { href: href("/evals"), label: t.nav.evals },
    { href: href("/fine-tuning"), label: t.nav.finetune },
  ];
  return (
    <header className="sticky top-0 z-40 border-b border-line/70 bg-bg/80 backdrop-blur-md supports-[backdrop-filter]:bg-bg/70">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded-full focus:bg-ink focus:px-4 focus:py-2 focus:text-bg"
      >
        {t.nav.skip}
      </a>
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-3 px-4 sm:px-6">
        <Link href={href("/")} className="rounded-lg" aria-label={t.nav.home}>
          <Logo />
        </Link>
        <nav aria-label={t.nav.main} className="ml-4 hidden items-center gap-1 md:flex">
          {nav.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "rounded-full px-3.5 py-2 text-sm font-medium text-ink-soft transition-colors hover:bg-surface-2 hover:text-ink",
                  active && "bg-surface-2 text-ink",
                )}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto flex items-center gap-1.5">
          <StatusBadge compact />
          <LanguageSwitcher />
          <ThemeToggle />
        </div>
      </div>
      <nav aria-label={t.nav.sections} className="flex gap-1 overflow-x-auto px-3 pb-2 md:hidden">
        {nav.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            aria-current={pathname === item.href ? "page" : undefined}
            className={cn(
              "shrink-0 rounded-full px-3 py-1.5 text-[0.82rem] font-medium text-ink-soft",
              pathname === item.href ? "bg-ink text-bg" : "bg-surface-2",
            )}
          >
            {item.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
