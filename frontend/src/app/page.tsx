"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState } from "react";

import { ResultCard } from "@/components/results/ResultCard";
import { DEFAULT_FILTERS, SearchPanel, type SearchFilters } from "@/components/search/SearchPanel";
import { useCatalog } from "@/hooks/useCatalog";
import { useGeolocation } from "@/hooks/useGeolocation";
import { useRecommendations } from "@/hooks/useRecommendations";
import { buildRecommendationRequest } from "@/lib/search";

// Leaflet necesita `window`: el mapa se carga sólo en el cliente.
const PlacesMap = dynamic(() => import("@/components/map/PlacesMap"), {
  ssr: false,
  loading: () => <div className="grid h-full place-items-center text-sm text-muted">Cargando mapa…</div>,
});

export default function ExplorePage() {
  const geo = useGeolocation();
  const { catalog } = useCatalog();
  const { data, explanations, loading, explaining, error, search } = useRecommendations();
  const [filters, setFilters] = useState<SearchFilters>(DEFAULT_FILTERS);
  const [activeId, setActiveId] = useState<string | null>(null);
  // Lugares descartados en la sesión; se asocian al resultado al que pertenecen.
  const [hidden, setHidden] = useState<{ source: typeof data; ids: ReadonlySet<string> }>({ source: null, ids: new Set() });
  const filtersRef = useRef(filters);
  useEffect(() => {
    filtersRef.current = filters;
  }, [filters]);

  const run = useCallback(
    (f: SearchFilters) => {
      setFilters(f);
      void search(buildRecommendationRequest(f, geo.position));
    },
    [search, geo.position],
  );

  // Busca al cargar y cada vez que cambia el punto de búsqueda (GPS o pin manual).
  useEffect(() => {
    void search(buildRecommendationRequest(filtersRef.current, geo.position));
  }, [search, geo.position]);

  const hiddenIds = hidden.source === data ? hidden.ids : new Set<string>();
  const items = (data?.results ?? []).filter((r) => !hiddenIds.has(r.place.id));
  const hide = (id: string) => setHidden({ source: data, ids: new Set(hiddenIds).add(id) });

  return (
    <div className="mx-auto grid h-[calc(100dvh-3.5rem)] max-w-screen-2xl grid-rows-[40dvh_1fr] lg:grid-cols-[minmax(380px,460px)_1fr] lg:grid-rows-1">
      <section className="order-2 flex min-h-0 flex-col gap-4 overflow-hidden p-4 lg:order-1">
        <SearchPanel
          catalog={catalog}
          filters={filters}
          onChange={setFilters}
          onSubmit={run}
          loading={loading}
          geo={geo}
        />

        {data && (
          <p className="text-xs text-muted" aria-live="polite">
            {items.length} lugares · {data.meta.mode === "city" ? "toda la ciudad" : `radio ${data.meta.radius_m! / 1000} km`}
            {data.meta.personalized && " · personalizado"} · motor {Math.round(data.meta.timings_ms.total ?? 0)} ms
          </p>
        )}
        {error && <p className="rounded-lg bg-accent-soft p-2 text-sm text-accent" role="alert">{error}</p>}

        <div className="-mx-1 flex-1 space-y-3 overflow-y-auto px-1 pb-6">
          {loading && !data && Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-36 animate-pulse rounded-[var(--radius-card)] bg-card" />
          ))}
          {data && items.length === 0 && (
            <div className="rounded-xl bg-card p-6 text-center text-sm text-muted">
              No encontramos lugares con esos filtros. Prueba ampliar el radio o activar “Explorar ciudad completa”.
            </div>
          )}
          {items.map((item) => (
            <ResultCard
              key={item.place.id}
              item={item}
              explanation={explanations[item.place.id]}
              explaining={explaining}
              active={activeId === item.place.id}
              onSelect={() => setActiveId(item.place.id)}
              onDismiss={() => hide(item.place.id)}
            />
          ))}
        </div>
      </section>

      <section className="order-1 min-h-0 lg:order-2" aria-label="Mapa de resultados">
        <PlacesMap
          center={geo.position}
          radiusM={data?.meta.radius_m ?? null}
          items={items}
          activeId={activeId}
          onSelect={setActiveId}
          onPickLocation={geo.setManual}
        />
      </section>
    </div>
  );
}
