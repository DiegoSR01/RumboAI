"use client";

import { useCallback } from "react";

import type { PlaceSummary, Preferences } from "@/lib/api/types";
import { useStored } from "@/lib/storage";

/** Datos del visitante que viven en su navegador: no hace falta cuenta para usarlos. */
export interface SavedPlace extends PlaceSummary {
  savedAt: string;
  areaLabel?: string;
}

const NO_SAVED: SavedPlace[] = [];
const NO_HIDDEN: string[] = [];

export function useSaved() {
  const [saved, setSaved] = useStored<SavedPlace[]>("rumbo.saved.v1", NO_SAVED);
  const isSaved = useCallback((id: string) => saved.some((p) => p.id === id), [saved]);
  const toggleSaved = useCallback(
    (place: PlaceSummary, areaLabel?: string) =>
      setSaved((prev) =>
        prev.some((p) => p.id === place.id)
          ? prev.filter((p) => p.id !== place.id)
          : [{ ...place, savedAt: new Date().toISOString(), areaLabel }, ...prev],
      ),
    [setSaved],
  );
  const remove = useCallback((id: string) => setSaved((prev) => prev.filter((p) => p.id !== id)), [setSaved]);
  return { saved, isSaved, toggleSaved, remove };
}

export function useHidden() {
  const [hidden, setHidden] = useStored<string[]>("rumbo.hidden.v1", NO_HIDDEN);
  const hide = useCallback((id: string) => setHidden((prev) => (prev.includes(id) ? prev : [...prev, id])), [setHidden]);
  const restoreAll = useCallback(() => setHidden([]), [setHidden]);
  return { hidden, hide, restoreAll };
}

export function usePreferences() {
  return useStored<Preferences | null>("rumbo.prefs.v1", null);
}

export function useGuideSeen() {
  return useStored<boolean>("rumbo.guide.v1", false);
}
