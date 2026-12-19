"use client";

import type { Category } from "@/lib/api/types";
import { CATEGORIES, CATEGORY_ORDER } from "@/lib/categories";

interface Props {
  selected: Category[];
  onToggle: (category: Category) => void;
}

export function CategoryChips({ selected, onToggle }: Props) {
  return (
    <div className="no-scrollbar -mx-5 flex gap-2 overflow-x-auto px-5" role="group" aria-label="Filtrar por tipo de lugar">
      {CATEGORY_ORDER.map((key) => {
        const { short, icon: Icon } = CATEGORIES[key]!;
        const active = selected.includes(key as Category);
        return (
          <button
            key={key}
            type="button"
            aria-pressed={active}
            onClick={() => onToggle(key as Category)}
            className={`flex h-9 shrink-0 items-center gap-1.5 rounded-full border px-3.5 text-sm transition-colors ${
              active ? "border-saffron bg-saffron font-semibold text-ink" : "border-line bg-surface text-ink-soft hover:border-ink/30"
            }`}
          >
            <Icon className="size-4" aria-hidden />
            {short}
          </button>
        );
      })}
    </div>
  );
}
