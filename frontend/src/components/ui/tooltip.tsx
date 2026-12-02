"use client";

import { Tooltip as T } from "radix-ui";
import { cn } from "@/lib/utils";

export function TooltipProvider({ children }: { children: React.ReactNode }) {
  return <T.Provider delayDuration={200} skipDelayDuration={300}>{children}</T.Provider>;
}

export function Tooltip({
  content,
  children,
  side = "top",
  className,
}: {
  content: React.ReactNode;
  children: React.ReactNode;
  side?: "top" | "bottom" | "left" | "right";
  className?: string;
}) {
  return (
    <T.Root>
      <T.Trigger asChild>{children}</T.Trigger>
      <T.Portal>
        <T.Content
          side={side}
          sideOffset={8}
          collisionPadding={12}
          className={cn(
            "z-50 max-w-64 rounded-lg bg-ink px-3 py-2 text-[0.8rem] leading-snug text-bg shadow-lg",
            "data-[state=delayed-open]:animate-in origin-(--radix-tooltip-content-transform-origin)",
            className,
          )}
        >
          {content}
          <T.Arrow className="fill-ink" width={10} height={5} />
        </T.Content>
      </T.Portal>
    </T.Root>
  );
}
