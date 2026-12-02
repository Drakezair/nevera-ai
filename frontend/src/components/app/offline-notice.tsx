"use client";

import { motion } from "framer-motion";
import { Moon, Play, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/i18n/client";

export function OfflineNotice({ onDemo, onRetry, message }: { onDemo: () => void; onRetry: () => void; message?: string }) {
  const { t } = useI18n();
  const o = t.app.offline;
  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      role="alert"
      className="flex flex-col gap-4 rounded-[var(--radius-lg)] border border-saffron/50 bg-saffron-soft/60 p-5 sm:flex-row sm:items-center"
    >
      <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-surface text-saffron-ink shadow-sm">
        <Moon className="size-6" aria-hidden />
      </span>
      <div className="flex-1">
        <p className="font-semibold">{o.title}</p>
        <p className="mt-0.5 text-sm text-ink-soft">
          {message ?? o.body}
        </p>
      </div>
      <div className="flex gap-2">
        <Button variant="ghost" size="sm" onClick={onRetry}>
          <RefreshCw aria-hidden /> {o.retry}
        </Button>
        <Button size="sm" onClick={onDemo}>
          <Play aria-hidden /> {o.demo}
        </Button>
      </div>
    </motion.div>
  );
}
