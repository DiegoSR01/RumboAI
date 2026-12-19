"use client";

import { Clock } from "lucide-react";

import { formatDistance } from "@/lib/format";

const RADII = [1_000, 3_000, 5_000, 10_000];

interface Props {
  radiusM: number;
  openNow: boolean;
  onRadius: (m: number) => void;
  onOpenNow: (v: boolean) => void;
}

export function FilterBar({ radiusM, openNow, onRadius, onOpenNow }: Props) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex rounded-full border border-line bg-surface p-0.5" role="radiogroup" aria-label="Distancia máxima">
        {RADII.map((r) => (
          <button
            key={r}
            type="button"
            role="radio"
            aria-checked={radiusM === r}
            onClick={() => onRadius(r)}
            className={`h-8 rounded-full px-3 text-xs font-medium transition-colors ${
              radiusM === r ? "bg-ink text-white" : "text-ink-soft hover:text-ink"
            }`}
          >
            {formatDistance(r)}
          </button>
        ))}
      </div>
      <button
        type="button"
        aria-pressed={openNow}
        onClick={() => onOpenNow(!openNow)}
        className={`flex h-9 items-center gap-1.5 rounded-full border px-3 text-xs font-medium transition-colors ${
          openNow ? "border-open bg-open-soft text-open" : "border-line bg-surface text-ink-soft hover:border-ink/30"
        }`}
      >
        <Clock className="size-3.5" aria-hidden />
        Abierto ahora
      </button>
    </div>
  );
}
