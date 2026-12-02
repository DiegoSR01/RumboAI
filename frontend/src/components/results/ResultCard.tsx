"use client";

import { useState } from "react";

import { Chip } from "@/components/ui/Chip";
import type { ExplanationOut, RecommendationItem } from "@/lib/api/types";
import { categoryIcon, formatDistance, formatPercent } from "@/lib/format";

import { PlaceActions } from "./PlaceActions";
import { ScoreBreakdown } from "./ScoreBreakdown";

interface Props {
  item: RecommendationItem;
  explanation?: ExplanationOut | null;
  explaining: boolean;
  active: boolean;
  onSelect: () => void;
  onDismiss: () => void;
}

const SOURCE_LABEL: Record<ExplanationOut["source"], string> = {
  llm: "IA",
  cache: "IA",
  template: "Resumen",
};

export function ResultCard({ item, explanation, explaining, active, onSelect, onDismiss }: Props) {
  const [expanded, setExpanded] = useState(false);
  const { place, score } = item;
  const exp = explanation ?? item.explanation;

  return (
    <article
      id={`place-${place.id}`}
      onMouseEnter={onSelect}
      className={`rounded-[var(--radius-card)] border bg-card p-4 shadow-sm transition ${
        active ? "border-accent ring-2 ring-accent/20" : "border-line"
      }`}
    >
      <header className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-sand text-sm font-bold">
          {item.rank}
        </span>
        <div className="min-w-0 flex-1">
          <h3 className="truncate font-semibold">
            <button onClick={onSelect} className="text-left hover:underline">
              {categoryIcon(place.category)} {place.name}
            </button>
          </h3>
          <p className="text-xs text-muted">
            {formatDistance(item.distance_m)}
            {place.address ? ` · ${place.address}` : ""}
            {item.open_now === true && <span className="ml-2 font-medium text-teal">Abierto ahora</span>}
            {item.open_now === false && <span className="ml-2 font-medium text-accent">Cerrado</span>}
          </p>
        </div>
        <div className="text-right" title="Puntaje híbrido RN-01">
          <div className="text-lg font-bold text-teal">{formatPercent(score.total)}</div>
          <div className="text-[10px] uppercase tracking-wide text-muted">afinidad</div>
        </div>
      </header>

      <div className="mt-3 min-h-10 text-sm leading-relaxed">
        {exp ? (
          <p>
            <span className="mr-1.5 rounded bg-teal-soft px-1.5 py-0.5 text-[10px] font-semibold uppercase text-teal">
              {SOURCE_LABEL[exp.source]}
            </span>
            {exp.text}
          </p>
        ) : explaining && item.rank <= 5 ? (
          <p className="animate-pulse text-muted">Generando por qué te lo recomendamos…</p>
        ) : place.description ? (
          <p className="line-clamp-2 text-muted">{place.description}</p>
        ) : null}
      </div>

      {(item.matched_tags.length > 0 || place.tags.length > 0) && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {item.matched_tags.map((t) => (
            <Chip key={t.tag} active tone="teal">✓ {t.label}</Chip>
          ))}
          {place.tags
            .filter((t) => !item.matched_tags.some((m) => m.tag === t.tag))
            .slice(0, 4)
            .map((t) => (
              <Chip key={t.tag}>{t.label}</Chip>
            ))}
        </div>
      )}

      <div className="mt-3 flex items-center justify-between">
        <button onClick={() => setExpanded((v) => !v)} className="text-xs text-muted underline-offset-2 hover:underline" aria-expanded={expanded}>
          {expanded ? "Ocultar desglose" : "Ver desglose del puntaje"}
        </button>
        {place.website && (
          <a href={place.website} target="_blank" rel="noopener noreferrer" className="text-xs text-teal hover:underline">
            Sitio web ↗
          </a>
        )}
      </div>
      {expanded && (
        <div className="mt-3 space-y-3 border-t border-line pt-3">
          <ScoreBreakdown score={score} />
          {place.opening_hours && <p className="text-xs text-muted">Horario (OSM): {place.opening_hours}</p>}
          <PlaceActions placeId={place.id} onDismiss={onDismiss} />
        </div>
      )}
    </article>
  );
}
