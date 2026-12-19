"use client";

import { LocateFixed, RotateCcw, SearchX, Sparkles } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";

import { CategoryChips } from "@/components/explore/CategoryChips";
import { ExperienceRail } from "@/components/explore/ExperienceRail";
import { ExploringOverlay } from "@/components/explore/ExploringOverlay";
import { FilterBar } from "@/components/explore/FilterBar";
import { Guide } from "@/components/explore/Guide";
import { PlaceDetail } from "@/components/explore/PlaceDetail";
import { ResultRow } from "@/components/explore/ResultRow";
import { SearchBar } from "@/components/explore/SearchBar";
import { useApi } from "@/components/providers/AppProviders";
import { DEFAULT_FILTERS, useExplore } from "@/hooks/useExplore";
import { useHidden, usePreferences, useSaved } from "@/hooks/useLocalData";
import type { LatLon } from "@/lib/api/types";
import { formatDistance, toggle } from "@/lib/format";

// Leaflet necesita `window`: el mapa se carga sólo en el cliente.
const ExploreMap = dynamic(() => import("@/components/map/ExploreMap"), {
  ssr: false,
  loading: () => <div className="h-full w-full animate-pulse bg-line/60" />,
});

const MAP_AREA = "Zona elegida en el mapa";

/** "Roma Norte, Ciudad de México, México" → "Roma Norte". */
function shortLabel(label: string): string {
  return label.split(",")[0]!.replace(/\s*\(tu ubicación\)$/, "").trim();
}

export default function ExplorePage() {
  const api = useApi();
  const explore = useExplore();
  const { destination, filters, data, results, explanations, status, notice, error } = explore;
  const { isSaved, toggleSaved } = useSaved();
  const { hidden, hide, restoreAll } = useHidden();
  const [prefs] = usePreferences();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [moved, setMoved] = useState<LatLon | null>(null);
  const [locating, setLocating] = useState(false);

  const busy = status === "preparing" || status === "exploring" || status === "loading";
  const opened = useMemo(() => results.find((r) => r.place.id === openId) ?? null, [results, openId]);
  const place = shortLabel(destination.label);

  // Una búsqueda nueva cierra la ficha abierta y el aviso de "buscar en esta zona".
  const [shownData, setShownData] = useState(data);
  if (shownData !== data) {
    setShownData(data);
    setOpenId(null);
    setActiveId(null);
    setMoved(null);
  }

  useEffect(() => {
    if (openId) document.getElementById("panel")?.scrollTo({ top: 0 });
  }, [openId]);

  async function searchHere() {
    if (!moved) return;
    setLocating(true);
    let label = MAP_AREA;
    try {
      const geo = await api.geoReverse(moved.lat, moved.lon);
      label = geo.label || geo.name || label;
    } catch {
      /* sin nombre: seguimos con la etiqueta genérica */
    }
    setLocating(false);
    setMoved(null);
    void explore.goTo({ ...moved, label, source: "map" });
  }

  const hiddenHere = (data?.results ?? []).filter((r) => hidden.includes(r.place.id)).length;
  const hasFilters = filters.categories.length > 0 || filters.openNow || filters.query.trim() !== "";

  return (
    <div className="relative flex h-[calc(100dvh-3.5rem)] flex-col overflow-hidden lg:block">
      <div className="relative z-[1000] p-3 lg:absolute lg:left-[476px] lg:right-5 lg:top-4 lg:p-0">
        <div className="mx-auto max-w-3xl">
          <SearchBar
            destination={destination}
            query={filters.query}
            busy={busy}
            onDestination={(dest, radiusM) => void explore.goTo(dest, radiusM)}
            onQuery={(query) => void explore.search({ query })}
          />
        </div>
      </div>

      <section className="relative h-[38dvh] shrink-0 lg:absolute lg:inset-0 lg:h-auto" aria-label="Mapa">
        <ExploreMap
          destination={destination}
          radiusM={filters.radiusM}
          items={results}
          activeId={openId ?? activeId}
          focusId={openId}
          onSelect={(id) => {
            setActiveId(id);
            setOpenId(id);
          }}
          onMoved={setMoved}
        />
        {moved && !busy && (
          <button
            type="button"
            onClick={searchHere}
            disabled={locating}
            className="absolute left-1/2 top-3 z-[1000] flex h-10 -translate-x-1/2 items-center gap-2 rounded-full bg-ink px-4 text-sm font-semibold text-white shadow-lg hover:bg-ink-soft lg:left-[calc(50%+230px)] lg:top-28"
          >
            <LocateFixed className="size-4" aria-hidden />
            {locating ? "Ubicando…" : "Buscar en esta zona"}
          </button>
        )}
        {status === "exploring" && <ExploringOverlay label={place} />}
      </section>

      <aside
        id="panel"
        className="scroll-quiet relative z-[1000] flex-1 overflow-y-auto bg-surface px-5 pb-10 pt-5 lg:absolute lg:bottom-4 lg:left-4 lg:top-4 lg:w-[440px] lg:flex-none lg:rounded-[26px] lg:shadow-[0_18px_48px_rgb(22_36_58_/_0.18)]"
      >
        {opened ? (
          <PlaceDetail
            key={opened.place.id}
            item={opened}
            explanation={explanations[opened.place.id]}
            saved={isSaved(opened.place.id)}
            onBack={() => setOpenId(null)}
            onToggleSave={() => toggleSaved(opened.place, destination.label)}
            onHide={() => {
              hide(opened.place.id);
              setOpenId(null);
            }}
          />
        ) : (
          <div className="flex flex-col gap-5">
            <header>
              <p className="text-sm text-muted">{destination.source === "gps" ? "Cerca de ti" : "Explorando"}</p>
              <h1 className="font-display text-[34px] font-bold leading-[1.02] tracking-[-0.025em]">
                {destination.label === MAP_AREA ? "¿Qué hacemos por aquí?" : `¿Qué hacemos en ${place}?`}
              </h1>
              <p className="mt-2 text-[15px] leading-snug text-ink-soft">
                Restaurantes, cafés, museos, parques y vida nocturna en cualquier ciudad del mundo. Dinos qué se te antoja o elige un plan.
              </p>
            </header>

            <Guide />

            <section aria-labelledby="plans-title">
              <h2 id="plans-title" className="mb-2.5 font-display text-lg font-semibold">
                Planes para hoy
              </h2>
              <ExperienceRail
                activeQuery={filters.query}
                onPick={(exp) =>
                  void explore.search(
                    filters.query === exp.query
                      ? { query: "", categories: [] }
                      : { query: exp.query, categories: exp.categories ?? [] },
                  )
                }
              />
            </section>

            <section className="flex flex-col gap-3" aria-label="Filtros">
              <CategoryChips
                selected={filters.categories}
                onToggle={(c) => void explore.search({ categories: toggle(filters.categories, c) })}
              />
              <FilterBar
                radiusM={filters.radiusM}
                openNow={filters.openNow}
                onRadius={(radiusM) => void explore.search({ radiusM })}
                onOpenNow={(openNow) => void explore.search({ openNow })}
              />
            </section>

            <section aria-labelledby="results-title" aria-busy={busy}>
              <div className="flex items-baseline justify-between gap-3">
                <h2 id="results-title" className="font-display text-lg font-semibold">
                  {busy ? "Buscando…" : results.length ? `${results.length} lugares para ti` : "Resultados"}
                </h2>
                {hasFilters && !busy && (
                  <button
                    type="button"
                    onClick={() => void explore.run(destination, { ...DEFAULT_FILTERS, radiusM: filters.radiusM })}
                    className="text-sm font-medium text-ink-soft underline-offset-2 hover:underline"
                  >
                    Limpiar
                  </button>
                )}
              </div>

              {data && !busy && (
                <p className="mt-1 text-[13px] text-muted">
                  A menos de {formatDistance(filters.radiusM)} de {destination.label === MAP_AREA ? "este punto" : place}
                  {prefs ? ", ajustado a tus gustos" : ""}.
                </p>
              )}

              {data && data.meta.understood.length > 0 && !busy && (
                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <Sparkles className="size-3.5 text-saffron-deep" aria-hidden />
                  <span className="text-xs text-muted">Entendimos:</span>
                  {data.meta.understood.map((u) => (
                    <span key={u} className="rounded-full bg-saffron-soft px-2.5 py-0.5 text-xs font-medium">
                      {u}
                    </span>
                  ))}
                </div>
              )}

              {notice && !busy && (
                <div className="mt-3 rounded-xl bg-saffron-soft p-3 text-sm text-ink-soft">
                  <p>{notice}</p>
                  <button
                    type="button"
                    onClick={() => void explore.run(destination, filters)}
                    className="mt-2 flex items-center gap-1.5 font-semibold text-ink underline-offset-2 hover:underline"
                  >
                    <RotateCcw className="size-3.5" aria-hidden />
                    Reintentar
                  </button>
                </div>
              )}

              {error && (
                <div className="mt-3 rounded-2xl bg-closed-soft p-4 text-sm text-closed" role="alert">
                  <p>{error}</p>
                  <button
                    type="button"
                    onClick={() => void explore.run(destination, filters)}
                    className="mt-3 flex items-center gap-1.5 rounded-full bg-closed px-3.5 py-1.5 text-sm font-semibold text-white"
                  >
                    <RotateCcw className="size-4" aria-hidden />
                    Reintentar
                  </button>
                </div>
              )}

              {busy && (
                <ul className="mt-3 space-y-3" aria-hidden>
                  {Array.from({ length: 4 }, (_, i) => (
                    <li key={i} className="flex gap-3.5 p-2.5">
                      <div className="size-[84px] animate-pulse rounded-xl bg-line" />
                      <div className="flex-1 space-y-2 py-1">
                        <div className="h-4 w-2/3 animate-pulse rounded bg-line" />
                        <div className="h-3 w-1/3 animate-pulse rounded bg-line" />
                        <div className="h-3 w-full animate-pulse rounded bg-line" />
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              {!busy && status === "ready" && results.length === 0 && (
                <div className="mt-4 flex flex-col items-center rounded-2xl bg-paper px-5 py-8 text-center">
                  <SearchX className="size-8 text-muted" aria-hidden />
                  <p className="mt-3 font-display text-lg font-semibold">Nada por aquí con esos filtros</p>
                  <p className="mt-1 text-sm text-muted">Amplía la distancia o quita filtros; también puedes mover el mapa a otra zona.</p>
                  <div className="mt-4 flex flex-wrap justify-center gap-2">
                    {filters.radiusM < 10_000 && (
                      <button
                        type="button"
                        onClick={() => void explore.search({ radiusM: Math.min(filters.radiusM * 2, 10_000) })}
                        className="rounded-full bg-ink px-4 py-2 text-sm font-semibold text-white"
                      >
                        Buscar hasta {formatDistance(Math.min(filters.radiusM * 2, 10_000))}
                      </button>
                    )}
                    {hasFilters && (
                      <button
                        type="button"
                        onClick={() => void explore.run(destination, { ...DEFAULT_FILTERS, radiusM: filters.radiusM })}
                        className="rounded-full border border-line bg-surface px-4 py-2 text-sm font-medium"
                      >
                        Quitar filtros
                      </button>
                    )}
                  </div>
                </div>
              )}

              {!busy && results.length > 0 && (
                <ul className="-mx-2.5 mt-3 space-y-1">
                  {results.map((item) => (
                    <ResultRow
                      key={item.place.id}
                      item={item}
                      explanation={explanations[item.place.id]}
                      active={activeId === item.place.id}
                      saved={isSaved(item.place.id)}
                      onOpen={() => setOpenId(item.place.id)}
                      onHover={() => setActiveId(item.place.id)}
                      onToggleSave={() => toggleSaved(item.place, destination.label)}
                    />
                  ))}
                </ul>
              )}

              {!busy && hiddenHere > 0 && (
                <button
                  type="button"
                  onClick={restoreAll}
                  className="mt-4 w-full rounded-full py-2 text-sm text-muted hover:bg-paper hover:text-ink"
                >
                  Mostrar {hiddenHere} {hiddenHere === 1 ? "lugar oculto" : "lugares ocultos"}
                </button>
              )}
            </section>
          </div>
        )}
      </aside>
    </div>
  );
}
