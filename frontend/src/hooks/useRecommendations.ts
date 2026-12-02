"use client";

import { useCallback, useRef, useState } from "react";

import { useApi } from "@/components/providers/AppProviders";
import { ApiError } from "@/lib/api/client";
import type { ExplanationOut, RecommendationRequest, RecommendationResponse } from "@/lib/api/types";

const EXPLAIN_TOP_K = 5;

/**
 * Búsqueda en dos fases (ADR-005):
 *   1. resultados del motor híbrido (rápidos, < 400 ms);
 *   2. explicaciones IA para el Top-5, que llegan después y se fusionan sin bloquear la UI.
 */
export function useRecommendations() {
  const api = useApi();
  const [data, setData] = useState<RecommendationResponse | null>(null);
  const [explanations, setExplanations] = useState<Record<string, ExplanationOut>>({});
  const [loading, setLoading] = useState(false);
  const [explaining, setExplaining] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  const search = useCallback(
    async (req: RecommendationRequest) => {
      controller.current?.abort(); // descarta búsquedas anteriores en vuelo
      const ctrl = new AbortController();
      controller.current = ctrl;
      setLoading(true);
      setError(null);
      setExplanations({});
      try {
        const res = await api.recommend({ ...req, explain: false }, ctrl.signal);
        if (ctrl.signal.aborted) return;
        setData(res);
        setLoading(false);

        const top = res.results.slice(0, EXPLAIN_TOP_K).map((r) => r.place.id);
        if (top.length === 0) return;
        setExplaining(true);
        try {
          const exp = await api.explain({ lat: req.lat, lon: req.lon, query: req.query, place_ids: top }, ctrl.signal);
          if (!ctrl.signal.aborted) {
            setExplanations(Object.fromEntries(exp.items.map((i) => [i.place_id, i.explanation])));
          }
        } catch (e) {
          // Las explicaciones son una mejora progresiva: su fallo nunca rompe la búsqueda.
          if (e instanceof ApiError && e.code === "rate_limited") setError(e.message);
        } finally {
          if (!ctrl.signal.aborted) setExplaining(false);
        }
      } catch (e) {
        if (ctrl.signal.aborted) return;
        setError(e instanceof Error ? e.message : "Error inesperado");
        setLoading(false);
      }
    },
    [api],
  );

  return { data, explanations, loading, explaining, error, search };
}
