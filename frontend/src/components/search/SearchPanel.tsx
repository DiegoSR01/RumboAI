"use client";

import { useState, type FormEvent } from "react";

import { Chip, Toggle } from "@/components/ui/Chip";
import type { GeoSource } from "@/hooks/useGeolocation";
import type { Budget, Catalog, Category } from "@/lib/api/types";
import type { FilterState } from "@/lib/search";
import { formatDistance, toggle } from "@/lib/format";

export type SearchFilters = FilterState;

export const DEFAULT_FILTERS: SearchFilters = {
  query: "",
  categories: [],
  radiusM: 5_000,
  exploreCity: false,
  openNow: false,
  budget: null,
};

const SUGGESTIONS = [
  "cafetería tranquila para trabajar con buen espresso",
  "museo de historia para ir en familia",
  "tacos de madrugada",
  "comida vegana con terraza",
];

interface Props {
  catalog: Catalog | null;
  filters: SearchFilters;
  onChange: (f: SearchFilters) => void;
  onSubmit: (f: SearchFilters) => void;
  loading: boolean;
  geo: { source: GeoSource; locating: boolean; error: string | null; locate: () => void };
}

export function SearchPanel({ catalog, filters, onChange, onSubmit, loading, geo }: Props) {
  const [showFilters, setShowFilters] = useState(false);
  const set = (patch: Partial<SearchFilters>) => onChange({ ...filters, ...patch });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    onSubmit(filters);
  };

  return (
    <form onSubmit={submit} className="space-y-3" role="search">
      <div className="flex gap-2">
        <label className="sr-only" htmlFor="q">¿Qué se te antoja?</label>
        <input
          id="q"
          value={filters.query}
          onChange={(e) => set({ query: e.target.value })}
          maxLength={300}
          placeholder="Ej. cafetería tranquila para trabajar con buen espresso"
          className="min-w-0 flex-1 rounded-xl border border-line bg-card px-4 py-2.5 text-sm shadow-sm outline-none focus:border-accent"
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded-xl bg-accent px-4 text-sm font-semibold text-white shadow-sm hover:brightness-95 disabled:opacity-60"
        >
          {loading ? "Buscando…" : "Buscar"}
        </button>
      </div>

      {!filters.query && (
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => onSubmit({ ...filters, query: s })}
              className="rounded-full bg-card px-2.5 py-1 text-xs text-muted shadow-sm hover:text-ink"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <button type="button" onClick={geo.locate} disabled={geo.locating} className="underline-offset-2 hover:underline">
          {geo.locating ? "Ubicando…" : "📍 Usar mi ubicación"}
        </button>
        <span>
          {geo.source === "browser" ? "Ubicación del dispositivo" : geo.source === "manual" ? "Punto elegido en el mapa" : "Toluca centro (clic en el mapa para cambiar)"}
        </span>
        <button type="button" onClick={() => setShowFilters((v) => !v)} className="font-medium text-ink" aria-expanded={showFilters}>
          {showFilters ? "Ocultar filtros" : "Filtros"}
        </button>
      </div>
      {geo.error && <p className="text-xs text-accent">{geo.error}</p>}

      {showFilters && (
        <div className="space-y-4 rounded-xl border border-line bg-card p-3">
          {catalog && (
            <fieldset>
              <legend className="mb-1.5 text-xs font-semibold uppercase text-muted">Categorías</legend>
              <div className="flex flex-wrap gap-1.5">
                {catalog.categories.map((c) => (
                  <Chip
                    key={c.value}
                    active={filters.categories.includes(c.value as Category)}
                    onClick={() => set({ categories: toggle(filters.categories, c.value as Category) })}
                  >
                    {c.label}
                  </Chip>
                ))}
              </div>
            </fieldset>
          )}

          <fieldset disabled={filters.exploreCity} className="disabled:opacity-40">
            <legend className="mb-1 flex w-full justify-between text-xs font-semibold uppercase text-muted">
              <span>Radio</span>
              <span className="font-normal normal-case">{formatDistance(filters.radiusM)}</span>
            </legend>
            <input
              type="range"
              min={500}
              max={25_000}
              step={500}
              value={filters.radiusM}
              onChange={(e) => set({ radiusM: Number(e.target.value) })}
              className="w-full accent-[var(--color-accent)]"
              aria-label="Radio de búsqueda"
            />
          </fieldset>

          <div className="flex flex-wrap gap-x-5 gap-y-2">
            <Toggle checked={filters.openNow} onChange={(v) => set({ openNow: v })} label="Abierto ahora" />
            <Toggle checked={filters.exploreCity} onChange={(v) => set({ exploreCity: v })} label="Explorar ciudad completa" />
          </div>

          {catalog && (
            <fieldset>
              <legend className="mb-1.5 text-xs font-semibold uppercase text-muted">Presupuesto</legend>
              <div className="flex gap-1.5">
                {catalog.budgets.map((b) => (
                  <Chip
                    key={b.value}
                    active={filters.budget === b.value}
                    onClick={() => set({ budget: filters.budget === b.value ? null : (b.value as Budget) })}
                  >
                    {b.label}
                  </Chip>
                ))}
              </div>
            </fieldset>
          )}
        </div>
      )}
    </form>
  );
}
