import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8", className)} aria-hidden>
      <rect x="6" y="3" width="20" height="26" rx="5" fill="var(--primary)" />
      <rect x="6" y="3" width="20" height="26" rx="5" fill="url(#lg)" opacity=".18" />
      <path d="M6 13h20" stroke="var(--primary-ink)" strokeWidth="1.6" opacity=".9" />
      <rect x="9.5" y="6.5" width="1.8" height="4" rx=".9" fill="var(--primary-ink)" />
      <rect x="9.5" y="16" width="1.8" height="6" rx=".9" fill="var(--primary-ink)" />
      <path d="M20 22c0-3 1.4-5.2 4-6.2-.2 2.9-1.5 5.1-4 6.2Z" fill="var(--saffron)" />
      <path d="M20 22c0-2.2-1-3.8-3-4.6.1 2.1 1.1 3.8 3 4.6Z" fill="var(--saffron)" opacity=".75" />
      <defs>
        <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="#fff" />
          <stop offset="1" stopColor="#fff" stopOpacity="0" />
        </linearGradient>
      </defs>
    </svg>
  );
}

export function Logo({ className }: { className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark />
      <span className="font-display text-[1.32rem] font-semibold leading-none tracking-tight">
        Nevera <span className="text-primary italic">AI</span>
      </span>
    </span>
  );
}
