"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Check, Clock } from "lucide-react";
import { useEffect, useState } from "react";
import { useI18n } from "@/i18n/client";

const CONF = ["alta", "alta", "alta", "media", "baja"] as const;

export function HeroIllustration() {
  const reduce = useReducedMotion();
  const { t } = useI18n();
  const h = t.landing.hero;
  const CHIPS = h.chips.map((name, i) => ({ name, conf: CONF[i] ?? "alta" }));
  const [visible, setVisible] = useState(reduce ? CONF.length : 0);

  useEffect(() => {
    if (reduce) return;
    const id = window.setInterval(() => setVisible((v) => (v >= CONF.length + 3 ? 0 : v + 1)), 900);
    return () => window.clearInterval(id);
  }, [reduce]);

  const shown = Math.min(visible, CHIPS.length);
  const recipeVisible = reduce || visible >= CHIPS.length + 1;

  return (
    <div className="relative mx-auto aspect-[5/4.6] w-full max-w-[540px] select-none" aria-hidden>
      <div className="absolute inset-[8%] rounded-full bg-[radial-gradient(closest-side,var(--saffron-soft),transparent)] opacity-80 blur-2xl" />

      <svg viewBox="0 0 520 480" className="relative h-full w-full drop-shadow-[0_30px_40px_rgb(60_40_20/0.18)]">
        <rect x="40" y="24" width="260" height="436" rx="34" fill="var(--surface)" stroke="var(--line-strong)" strokeWidth="2" />
        <rect x="58" y="42" width="224" height="400" rx="22" fill="var(--bg-subtle)" />
        <rect x="58" y="42" width="224" height="400" rx="22" fill="url(#inner)" />
        {[150, 258, 356].map((y) => (
          <g key={y}>
            <rect x="58" y={y} width="224" height="7" fill="var(--line-strong)" opacity=".75" />
            <rect x="58" y={y + 7} width="224" height="5" fill="var(--line)" opacity=".7" />
          </g>
        ))}
        <g>
          <path d="M84 72h40v74H84z" fill="#fdfdfb" stroke="#9db3cf" strokeWidth="2" />
          <path d="M84 72l20-16 20 16z" fill="#e7eef7" stroke="#9db3cf" strokeWidth="2" strokeLinejoin="round" />
          <rect x="84" y="98" width="40" height="18" fill="#3a74c9" />
          <rect x="140" y="128" width="96" height="20" rx="4" fill="#c7ab80" />
          {[150, 176, 202].map((x) => (
            <ellipse key={x} cx={x + 8} cy="118" rx="12" ry="16" fill="#f7efe1" stroke="#d6c4a3" strokeWidth="1.5" />
          ))}
        </g>
        <g>
          <circle cx="98" cy="232" r="22" fill="#d8392c" />
          <path d="M98 210l-7 7h14z" fill="#2f7d45" />
          <circle cx="140" cy="236" r="19" fill="#e04a35" />
          <path d="M140 217l-6 6h12z" fill="#2f7d45" />
          <ellipse cx="196" cy="238" rx="24" ry="17" fill="#f2d03d" stroke="#d1ad1f" strokeWidth="1.5" />
          <ellipse cx="244" cy="240" rx="21" ry="15" fill="#f5d84f" stroke="#d1ad1f" strokeWidth="1.5" />
        </g>
        <g>
          <path d="M80 344l78-34v34z" fill="#f2c34a" stroke="#c8981c" strokeWidth="1.5" strokeLinejoin="round" />
          <circle cx="130" cy="333" r="4" fill="#d6a42b" />
          <circle cx="145" cy="326" r="3" fill="#d6a42b" />
          <path d="M184 344c-4-30 8-48 26-54 18 6 30 24 26 54z" fill="#4f9a55" />
          <path d="M210 290v54M196 312l14 10 14-10" stroke="#2f6e3a" strokeWidth="2" fill="none" />
        </g>
        <rect x="74" y="378" width="192" height="50" rx="12" fill="var(--surface)" opacity=".85" stroke="var(--line-strong)" />
        <rect x="150" y="396" width="40" height="6" rx="3" fill="var(--line-strong)" />
        <motion.g
          initial={{ y: 0 }}
          animate={reduce ? { y: 150 } : { y: [0, 360, 0] }}
          transition={{ duration: 4.2, repeat: Infinity, ease: "easeInOut" }}
        >
          <rect x="52" y="48" width="236" height="46" fill="url(#beam)" />
          <rect x="52" y="92" width="236" height="2.5" rx="1" fill="var(--primary)" />
        </motion.g>
        {[
          "M50 70V44a10 10 0 0 1 10-10h24",
          "M290 70V44a10 10 0 0 0-10-10h-24",
          "M50 418v26a10 10 0 0 0 10 10h24",
          "M290 418v26a10 10 0 0 1-10 10h-24",
        ].map((d) => (
          <path key={d} d={d} stroke="var(--primary)" strokeWidth="3.5" fill="none" strokeLinecap="round" />
        ))}

        <defs>
          <linearGradient id="beam" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="var(--primary)" stopOpacity="0" />
            <stop offset="1" stopColor="var(--primary)" stopOpacity=".28" />
          </linearGradient>
          <radialGradient id="inner" cx=".5" cy="0" r="1">
            <stop offset="0" stopColor="#fff8e6" stopOpacity=".7" />
            <stop offset=".6" stopColor="#fff8e6" stopOpacity="0" />
          </radialGradient>
        </defs>
      </svg>
      <ul className="absolute right-0 top-[7%] flex w-[44%] flex-col items-start gap-2">
        <AnimatePresence>
          {CHIPS.slice(0, shown).map((c, i) => (
            <motion.li
              key={c.name}
              initial={{ opacity: 0, x: -24, scale: 0.9 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, transition: { duration: 0.2, delay: (CHIPS.length - i) * 0.03 } }}
              transition={{ type: "spring", stiffness: 380, damping: 26 }}
              className={
                "inline-flex items-center gap-1.5 rounded-full border bg-surface px-3 py-1.5 text-[0.8rem] font-semibold shadow-md sm:text-sm " +
                (c.conf === "baja" ? "border-dashed border-saffron text-saffron-ink" : "border-line text-ink")
              }
            >
              <span
                className={
                  "size-1.5 rounded-full " +
                  (c.conf === "alta" ? "bg-basil" : c.conf === "media" ? "bg-saffron" : "bg-saffron/50")
                }
              />
              {c.name}
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
      <AnimatePresence>
        {recipeVisible && (
          <motion.div
            initial={{ opacity: 0, y: 18, rotate: 0 }}
            animate={{ opacity: 1, y: 0, rotate: -2.5 }}
            exit={{ opacity: 0, y: 10 }}
            transition={{ type: "spring", stiffness: 260, damping: 24 }}
            className="absolute bottom-[4%] right-[1%] w-[52%] rounded-2xl border border-line bg-surface p-3.5 shadow-lg sm:p-4"
          >
            <p className="eyebrow !text-[0.6rem]">{h.recipeEyebrow}</p>
            <p className="mt-1 font-display text-[0.98rem] font-semibold leading-tight sm:text-lg">{h.recipeTitle}</p>
            <div className="mt-2 flex items-center gap-3 text-[0.72rem] text-muted sm:text-xs">
              <span className="inline-flex items-center gap-1">
                <Clock className="size-3.5" /> 25 min
              </span>
              <span className="inline-flex items-center gap-1 text-basil-ink">
                <Check className="size-3.5" /> {h.haveOf}
              </span>
            </div>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-surface-2">
              <motion.div
                className="h-full rounded-full bg-basil"
                initial={{ width: 0 }}
                animate={{ width: "80%" }}
                transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1], delay: 0.15 }}
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
