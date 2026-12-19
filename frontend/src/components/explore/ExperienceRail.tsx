"use client";

import { EXPERIENCES, type Experience } from "@/lib/experiences";

interface Props {
  activeQuery: string;
  onPick: (exp: Experience) => void;
}

/** Planes listos para tocar: la forma más rápida de empezar sin escribir nada. */
export function ExperienceRail({ activeQuery, onPick }: Props) {
  return (
    <div className="no-scrollbar -mx-5 flex snap-x gap-2.5 overflow-x-auto px-5 pb-1">
      {EXPERIENCES.map((exp) => {
        const active = activeQuery === exp.query;
        return (
          <button
            key={exp.id}
            type="button"
            onClick={() => onPick(exp)}
            aria-pressed={active}
            className={`group flex w-[132px] shrink-0 snap-start flex-col items-start gap-2 rounded-2xl border p-3 text-left transition-colors ${
              active ? "border-ink bg-ink text-white" : "border-line bg-surface hover:border-ink/30"
            }`}
          >
            <span className="text-2xl leading-none" aria-hidden>
              {exp.glyph}
            </span>
            <span className="font-display text-[15px] font-semibold leading-tight">{exp.title}</span>
            <span className={`text-xs leading-snug ${active ? "text-white/75" : "text-muted"}`}>{exp.hint}</span>
          </button>
        );
      })}
    </div>
  );
}
