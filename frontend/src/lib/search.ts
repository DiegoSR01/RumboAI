import type { LatLon, RecommendationRequest } from "./api/types";

export interface FilterState {
  query: string;
  categories: NonNullable<RecommendationRequest["categories"]>;
  radiusM: number;
  exploreCity: boolean;
  openNow: boolean;
  budget: RecommendationRequest["budget"];
}

/** Traduce el estado de la UI al contrato del backend (sin campos vacíos). */
export function buildRecommendationRequest(f: FilterState, at: LatLon, limit = 15): RecommendationRequest {
  const query = f.query.trim();
  return {
    lat: at.lat,
    lon: at.lon,
    limit,
    query: query || null,
    categories: f.categories.length ? f.categories : null,
    radius_m: f.exploreCity ? null : f.radiusM,
    explore_city: f.exploreCity,
    open_now: f.openNow,
    budget: f.budget ?? null,
    explain: false,
  };
}
