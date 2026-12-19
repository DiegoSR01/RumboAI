"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useApi } from "@/components/providers/AppProviders";
import { ApiError } from "@/lib/api/client";
import type { Category, ExplanationOut, RecommendationResponse } from "@/lib/api/types";
import { buildRecommendationRequest, type FilterState } from "@/lib/search";

import { useHidden, usePreferences } from "./useLocalData";

export type DestinationSource = "default" | "gps" | "search" | "map" | "link";

export interface Destination {
  lat: number;
  lon: number;
  label: string;
  source: DestinationSource;
}

export type ExploreStatus = "idle" | "preparing" | "exploring" | "loading" | "ready" | "error";

export const DEFAULT_DESTINATION: Destination = {
  lat: 19.4326,
  lon: -99.1332,
  label: "Ciudad de México",
  source: "default",
};

export const DEFAULT_FILTERS: FilterState = {
  query: "",
  categories: [],
  radiusM: 3_000,
  openNow: false,
  budget: null,
};

const EXPLAIN_TOP_K = 5;
const EXPLORING_AFTER_MS = 700;

/** Lee destino y búsqueda del enlace (?at=lat,lon&in=Nombre&q=...&r=3000&c=cafe,bar). */
function fromUrl(): { dest: Destination; filters: FilterState } | null {
  if (typeof window === "undefined") return null;
  const p = new URLSearchParams(window.location.search);
  const at = p.get("at")?.split(",").map(Number);
  if (!at || at.length !== 2 || at.some((n) => !Number.isFinite(n))) return null;
  const radius = Number(p.get("r"));
  return {
    dest: { lat: at[0]!, lon: at[1]!, label: p.get("in") || "Zona compartida", source: "link" },
    filters: {
      ...DEFAULT_FILTERS,
      query: p.get("q") ?? "",
      radiusM: Number.isFinite(radius) && radius >= 500 ? Math.min(radius, 25_000) : DEFAULT_FILTERS.radiusM,
      categories: (p.get("c")?.split(",").filter(Boolean) ?? []) as Category[],
      openNow: p.get("open") === "1",
    },
  };
}

function toUrl(dest: Destination, f: FilterState): void {
  const p = new URLSearchParams();
  p.set("at", `${dest.lat.toFixed(5)},${dest.lon.toFixed(5)}`);
  p.set("in", dest.label);
  if (f.query.trim()) p.set("q", f.query.trim());
  if (f.radiusM !== DEFAULT_FILTERS.radiusM) p.set("r", String(f.radiusM));
  if (f.categories.length) p.set("c", f.categories.join(","));
  if (f.openNow) p.set("open", "1");
  window.history.replaceState(null, "", `${window.location.pathname}?${p}`);
}

/**
 * Orquesta la exploración: asegurar cobertura de la zona → recomendar → explicar el Top-5.
 * Cada búsqueda cancela la anterior; las explicaciones nunca bloquean la lista.
 */
export function useExplore() {
  const api = useApi();
  const [prefs] = usePreferences();
  const { hidden } = useHidden();
  const [destination, setDestination] = useState<Destination>(DEFAULT_DESTINATION);
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTERS);
  const [data, setData] = useState<RecommendationResponse | null>(null);
  const [explanations, setExplanations] = useState<Record<string, ExplanationOut>>({});
  const [status, setStatus] = useState<ExploreStatus>("idle");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const prefsRef = useRef(prefs);
  useEffect(() => {
    prefsRef.current = prefs;
  }, [prefs]);

  const run = useCallback(
    async (dest: Destination, f: FilterState) => {
      controller.current?.abort();
      const ctrl = new AbortController();
      controller.current = ctrl;
      setDestination(dest);
      setFilters(f);
      setError(null);
      setNotice(null);
      setExplanations({});
      setStatus("preparing");
      toUrl(dest, f);

      const slow = window.setTimeout(() => !ctrl.signal.aborted && setStatus("exploring"), EXPLORING_AFTER_MS);
      try {
        try {
          const area = await api.ensureArea(dest.lat, dest.lon, f.radiusM, ctrl.signal);
          if (area.status === "unavailable") {
            setNotice("OpenStreetMap no respondió para explorar esta zona; te mostramos lo que ya conocemos.");
          }
        } catch (e) {
          if (ctrl.signal.aborted) return;
          if (e instanceof ApiError && e.code === "rate_limited") setNotice(e.message);
        } finally {
          window.clearTimeout(slow);
        }
        if (ctrl.signal.aborted) return;

        setStatus("loading");
        const req = buildRecommendationRequest(f, dest, prefsRef.current);
        const res = await api.recommend(req, ctrl.signal);
        if (ctrl.signal.aborted) return;
        setData(res);
        setStatus("ready");

        const top = res.results.slice(0, EXPLAIN_TOP_K).map((r) => r.place.id);
        if (top.length) {
          api
            .explain(
              { lat: dest.lat, lon: dest.lon, query: req.query, place_ids: top, preferences: req.preferences },
              ctrl.signal,
            )
            .then((exp) => {
              if (!ctrl.signal.aborted) {
                setExplanations(Object.fromEntries(exp.items.map((i) => [i.place_id, i.explanation])));
              }
            })
            .catch(() => undefined); // mejora progresiva: nunca rompe la lista
        }
      } catch (e) {
        if (ctrl.signal.aborted) return;
        setStatus("error");
        setError(
          e instanceof ApiError
            ? e.message
            : "No pudimos conectar con el servidor. Si es la primera visita del día, puede tardar un minuto en despertar.",
        );
      }
    },
    [api],
  );

  // Primera carga: enlace compartido o destino por defecto.
  const booted = useRef(false);
  useEffect(() => {
    if (booted.current) return;
    booted.current = true;
    const shared = fromUrl();
    void run(shared?.dest ?? DEFAULT_DESTINATION, shared?.filters ?? DEFAULT_FILTERS);
  }, [run]);

  const results = useMemo(
    () => (data?.results ?? []).filter((r) => !hidden.includes(r.place.id)),
    [data, hidden],
  );

  return {
    destination,
    filters,
    data,
    results,
    explanations,
    status,
    notice,
    error,
    run,
    search: (patch: Partial<FilterState>) => run(destination, { ...filters, ...patch }),
    goTo: (dest: Destination, radiusM?: number) =>
      run(dest, { ...filters, radiusM: radiusM ? Math.min(Math.max(radiusM, 1_000), 10_000) : filters.radiusM }),
  };
}

export type Explore = ReturnType<typeof useExplore>;
