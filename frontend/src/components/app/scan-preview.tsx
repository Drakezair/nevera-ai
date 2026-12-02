"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useEffect, useState } from "react";
import { useI18n } from "@/i18n/client";
import { fmt, plural } from "@/i18n/config";

export function ScanPreview({ src, queueAhead }: { src: string; queueAhead: number }) {
  const reduce = useReducedMotion();
  const { t } = useI18n();
  const sc = t.app.scan;
  const MESSAGES = sc.messages;
  const [msg, setMsg] = useState(0);
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    const t0 = Date.now();
    const id = window.setInterval(() => {
      const s = Math.floor((Date.now() - t0) / 1000);
      setElapsed(s);
      setMsg(Math.min(MESSAGES.length - 1, Math.floor(s / 3)));
    }, 500);
    return () => window.clearInterval(id);
  }, [MESSAGES.length]);

  return (
    <div className="mx-auto grid max-w-xl gap-5" role="status" aria-live="polite">
      <div className="relative overflow-hidden rounded-[var(--radius-xl)] border border-line bg-ink shadow-lg">
        {/* eslint-disable-next-line @next/next/no-img-element -- local blob URL */}
        <img src={src} alt={sc.alt} className="max-h-[60vh] w-full object-contain opacity-90" />
        <div className="absolute inset-0 bg-[linear-gradient(transparent_96%,rgb(255_255_255/0.07)_96%),linear-gradient(90deg,transparent_96%,rgb(255_255_255/0.07)_96%)] bg-[size:28px_28px]" aria-hidden />
        {!reduce && (
          <motion.div
            className="absolute inset-x-0 h-24"
            style={{ background: "linear-gradient(to bottom, transparent, color-mix(in oklab, var(--primary) 35%, transparent))" }}
            initial={{ top: "-25%" }}
            animate={{ top: ["-25%", "100%"] }}
            transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
            aria-hidden
          >
            <div className="absolute inset-x-0 bottom-0 h-0.5 bg-primary shadow-[0_0_18px_4px_var(--primary)]" />
          </motion.div>
        )}
        {["left-3 top-3 border-l-[3px] border-t-[3px] rounded-tl-xl", "right-3 top-3 border-r-[3px] border-t-[3px] rounded-tr-xl", "bottom-3 left-3 border-b-[3px] border-l-[3px] rounded-bl-xl", "bottom-3 right-3 border-b-[3px] border-r-[3px] rounded-br-xl"].map((c) => (
          <span key={c} className={`absolute size-8 border-primary ${c}`} aria-hidden />
        ))}
      </div>
      <div className="text-center">
        <motion.p key={msg} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="font-display text-xl font-semibold">
          {queueAhead > 0 ? fmt(sc.waiting, { n: queueAhead, req: plural(queueAhead, sc.req[0], sc.req[1]) }) : MESSAGES[msg]}
        </motion.p>
        <p className="mt-1 text-sm text-muted">
          {fmt(sc.footer, { s: elapsed })}
          {elapsed > 25 && sc.slow}
        </p>
      </div>
    </div>
  );
}
