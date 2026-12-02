"use client";

import { Camera, ImageUp, Keyboard, Play } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ACCEPTED_TYPES } from "@/lib/image";
import { useI18n } from "@/i18n/client";
import { cn } from "@/lib/utils";

export function PhotoStep({
  onFile,
  onDemo,
  onManual,
  disabled,
  children,
}: {
  onFile: (f: File) => void;
  onDemo: () => void;
  onManual: () => void;
  disabled?: boolean;
  children?: React.ReactNode;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const cameraRef = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const { t } = useI18n();
  const p = t.app.photo;

  const pick = (files: FileList | null) => {
    const f = files?.[0];
    if (f) onFile(f);
  };

  return (
    <div className="grid gap-8">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          if (!disabled) pick(e.dataTransfer.files);
        }}
        className={cn(
          "relative flex flex-col items-center justify-center overflow-hidden rounded-[var(--radius-xl)] border-2 border-dashed px-6 py-14 text-center transition-all sm:py-20",
          drag ? "scale-[1.01] border-primary bg-primary-soft/60" : "border-line-strong bg-surface",
        )}
      >
        <div className="paper pointer-events-none absolute inset-0 opacity-60" aria-hidden />
        <span className="relative grid size-16 place-items-center rounded-3xl bg-primary-soft text-primary-soft-ink shadow-sm">
          <ImageUp className="size-8" aria-hidden />
        </span>
        <h2 className="relative mt-5 text-3xl font-semibold">{p.title}</h2>
        <p className="relative mt-2 max-w-md text-ink-soft">
          {p.body}
        </p>
        <div className="relative mt-7 flex flex-wrap justify-center gap-3">
          <Button size="lg" onClick={() => cameraRef.current?.click()} disabled={disabled} className="sm:hidden">
            <Camera aria-hidden /> {p.takePhoto}
          </Button>
          <Button size="lg" variant="primary" onClick={() => inputRef.current?.click()} disabled={disabled} className="hidden sm:inline-flex">
            <ImageUp aria-hidden /> {p.choose}
          </Button>
          <Button size="lg" variant="outline" onClick={() => inputRef.current?.click()} disabled={disabled} className="sm:hidden">
            <ImageUp aria-hidden /> {p.gallery}
          </Button>
        </div>
        <p className="relative mt-4 text-xs text-muted">{p.hint}</p>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED_TYPES.join(",")}
          className="sr-only"
          tabIndex={-1}
          aria-label={p.chooseAria}
          onChange={(e) => {
            pick(e.target.files);
            e.target.value = "";
          }}
        />
        <input
          ref={cameraRef}
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          tabIndex={-1}
          aria-label={p.cameraAria}
          onChange={(e) => {
            pick(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-sm">
        <button type="button" onClick={onDemo} className="inline-flex items-center gap-1.5 font-semibold text-primary hover:underline">
          <Play className="size-4" aria-hidden /> {p.demo}
        </button>
        <button type="button" onClick={onManual} className="inline-flex items-center gap-1.5 font-semibold text-ink-soft hover:text-ink hover:underline">
          <Keyboard className="size-4" aria-hidden /> {p.manual}
        </button>
      </div>
      {children}
    </div>
  );
}
