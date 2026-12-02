"use client";

import { useHealth, type LLMStatus } from "@/components/health-provider";
import { Tooltip } from "@/components/ui/tooltip";
import { useI18n } from "@/i18n/client";
import { cn } from "@/lib/utils";

const STYLE: Record<LLMStatus, { tone: string; dot: string }> = {
  checking: { tone: "text-muted", dot: "bg-line-strong animate-pulse" },
  online: { tone: "text-basil-ink", dot: "bg-basil" },
  mock: { tone: "text-saffron-ink", dot: "bg-saffron" },
  degraded: { tone: "text-saffron-ink", dot: "bg-saffron" },
  offline: { tone: "text-primary-soft-ink", dot: "bg-primary" },
  "api-down": { tone: "text-primary-soft-ink", dot: "bg-primary" },
};

export function StatusBadge({ className, compact }: { className?: string; compact?: boolean }) {
  const { status, health } = useHealth();
  const { t } = useI18n();
  const c = { ...STYLE[status], ...t.status[status] };
  const models = health ? `${health.models.vision} · ${health.models.text}` : null;
  return (
    <Tooltip
      side="bottom"
      content={
        <span className="block">
          {c.tip}
          {models && <span className="mt-1 block font-mono text-[0.7rem] opacity-70">{models}</span>}
        </span>
      }
    >
      <button
        type="button"
        aria-label={`${t.status.prefix}: ${c.label}. ${c.tip}`}
        className={cn(
          "inline-flex h-8 items-center gap-2 rounded-full border border-line bg-surface/80 px-3 text-xs font-semibold shadow-sm backdrop-blur transition-colors hover:border-line-strong",
          c.tone,
          className,
        )}
      >
        <span className="relative flex size-2">
          {(status === "online" || status === "mock") && (
            <span className={cn("absolute inline-flex size-full animate-ping rounded-full opacity-60", c.dot)} />
          )}
          <span className={cn("relative inline-flex size-2 rounded-full", c.dot)} />
        </span>
        <span className={cn(compact && "sr-only lg:not-sr-only")}>{c.label}</span>
      </button>
    </Tooltip>
  );
}
