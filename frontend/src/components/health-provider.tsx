"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

export type LLMStatus = "checking" | "online" | "mock" | "degraded" | "offline" | "api-down";

interface HealthCtx {
  status: LLMStatus;
  health: HealthResponse | null;
  refresh: () => Promise<void>;
  checkedAt: number | null;
}

const Ctx = createContext<HealthCtx>({ status: "checking", health: null, refresh: async () => {}, checkedAt: null });

function toStatus(h: HealthResponse): LLMStatus {
  if (h.llm.status === "down") return "offline";
  if (h.llm.status === "degraded") return "degraded";
  return h.llm_mode === "mock" ? "mock" : "online";
}

export function HealthProvider({ children }: { children: React.ReactNode }) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [status, setStatus] = useState<LLMStatus>("checking");
  const [checkedAt, setCheckedAt] = useState<number | null>(null);
  const inflight = useRef<AbortController | null>(null);

  const refresh = useCallback(async () => {
    inflight.current?.abort();
    const ctrl = new AbortController();
    inflight.current = ctrl;
    try {
      const h = await api.health(ctrl.signal);
      setHealth(h);
      setStatus(toStatus(h));
    } catch {
      if (!ctrl.signal.aborted) {
        setHealth(null);
        setStatus("api-down");
      }
    } finally {
      if (!ctrl.signal.aborted) setCheckedAt(Date.now());
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- syncs with an external system
    void refresh();
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") void refresh();
    }, 30_000);
    const onVis = () => document.visibilityState === "visible" && void refresh();
    document.addEventListener("visibilitychange", onVis);
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", onVis);
      inflight.current?.abort();
    };
  }, [refresh]);

  const value = useMemo(() => ({ status, health, refresh, checkedAt }), [status, health, refresh, checkedAt]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useHealth = () => useContext(Ctx);
