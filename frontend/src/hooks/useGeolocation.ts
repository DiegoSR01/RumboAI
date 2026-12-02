"use client";

import { useCallback, useState } from "react";

import type { LatLon } from "@/lib/api/types";
import { DEFAULT_CENTER } from "@/lib/format";

export type GeoSource = "default" | "browser" | "manual";

interface GeoState {
  position: LatLon;
  source: GeoSource;
  locating: boolean;
  error: string | null;
}

/** RF-03: ubicación por API del navegador o por pin manual en el mapa. */
export function useGeolocation(initial: LatLon = DEFAULT_CENTER) {
  const [state, setState] = useState<GeoState>({
    position: initial,
    source: "default",
    locating: false,
    error: null,
  });

  const locate = useCallback(() => {
    if (!("geolocation" in navigator)) {
      setState((s) => ({ ...s, error: "Tu navegador no permite geolocalización" }));
      return;
    }
    setState((s) => ({ ...s, locating: true, error: null }));
    navigator.geolocation.getCurrentPosition(
      ({ coords }) =>
        setState({
          position: { lat: coords.latitude, lon: coords.longitude },
          source: "browser",
          locating: false,
          error: null,
        }),
      (err) =>
        setState((s) => ({
          ...s,
          locating: false,
          error: err.code === err.PERMISSION_DENIED ? "Permiso de ubicación denegado" : "No pudimos obtener tu ubicación",
        })),
      { enableHighAccuracy: true, timeout: 10_000, maximumAge: 60_000 },
    );
  }, []);

  const setManual = useCallback((position: LatLon) => {
    setState({ position, source: "manual", locating: false, error: null });
  }, []);

  return { ...state, locate, setManual };
}
