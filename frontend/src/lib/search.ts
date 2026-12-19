import type { Budget, Category, LatLon, Preferences, RecommendationRequest } from "./api/types";

export interface FilterState {
  query: string;
  categories: Category[];
  radiusM: number;
  openNow: boolean;
  budget: Budget | null;
}

/** Traduce el estado de la UI al contrato del backend (sin campos vacíos). */
export function buildRecommendationRequest(
  f: FilterState,
  at: LatLon,
  preferences?: Preferences | null,
  limit = 20,
): RecommendationRequest {
  const query = f.query.trim();
  return {
    lat: at.lat,
    lon: at.lon,
    limit,
    query: query || null,
    categories: f.categories.length ? f.categories : null,
    radius_m: f.radiusM,
    explore_city: false,
    open_now: f.openNow,
    budget: f.budget ?? null,
    explain: false,
    preferences: preferences ?? null,
  };
}
