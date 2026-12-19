"use client";

import { Heart } from "lucide-react";

import type { ExplanationOut, RecommendationItem } from "@/lib/api/types";
import { categoryStyle } from "@/lib/categories";
import { formatDistance } from "@/lib/format";

import { OpenBadge } from "./OpenBadge";
import { PlaceThumb } from "./PlaceThumb";

interface Props {
  item: RecommendationItem;
  explanation?: ExplanationOut;
  active: boolean;
  saved: boolean;
  onOpen: () => void;
  onHover: () => void;
  onToggleSave: () => void;
}

export function ResultRow({ item, explanation, active, saved, onOpen, onHover, onToggleSave }: Props) {
  const { place, score } = item;
  const style = categoryStyle(place.category);
  const why = explanation?.text ?? item.explanation?.text;
  const match = Math.round(score.total * 100);

  return (
    <li
      id={`place-${place.id}`}
      onMouseEnter={onHover}
      className={`group relative flex gap-3.5 rounded-2xl p-2.5 transition-colors ${active ? "bg-saffron-soft" : "hover:bg-paper"}`}
    >
      <button type="button" onClick={onOpen} className="absolute inset-0 rounded-2xl" aria-label={`Ver ${place.name}`} />
      <div className="relative shrink-0">
        <PlaceThumb image={place.image} category={place.category} name={place.name} className="size-[84px] rounded-xl" />
        <span
          className={`absolute -left-1.5 -top-1.5 grid size-6 place-items-center rounded-full border-2 border-surface text-[11px] font-bold ${
            item.rank <= 3 ? "bg-saffron text-ink" : "bg-ink text-white"
          }`}
        >
          {item.rank}
        </span>
      </div>

      <div className="min-w-0 flex-1 py-0.5">
        <div className="flex items-start gap-2">
          <h3 className="min-w-0 flex-1 truncate font-display text-[16px] font-semibold leading-snug">{place.name}</h3>
          <button
            type="button"
            onClick={onToggleSave}
            aria-pressed={saved}
            aria-label={saved ? `Quitar ${place.name} de guardados` : `Guardar ${place.name}`}
            className="relative z-10 -m-1 rounded-full p-1.5 text-muted hover:bg-surface hover:text-closed"
          >
            <Heart className={`size-[18px] ${saved ? "fill-closed text-closed" : ""}`} />
          </button>
        </div>
        <p className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-muted">
          <span>{style.label}</span>
          <span aria-hidden>·</span>
          <span>{formatDistance(item.distance_m)}</span>
          <OpenBadge open={item.open_now} />
        </p>
        {why && <p className="mt-1.5 line-clamp-2 text-[13px] leading-snug text-ink-soft">{why}</p>}
        <div className="mt-2 flex items-center gap-2" title="Qué tan bien encaja con tu búsqueda y tus gustos">
          <div className="h-1.5 w-20 overflow-hidden rounded-full bg-line" aria-hidden>
            <div className="h-full rounded-full bg-saffron-deep" style={{ width: `${match}%` }} />
          </div>
          <span className="text-xs font-medium text-ink-soft">{match}% para ti</span>
        </div>
      </div>
    </li>
  );
}
