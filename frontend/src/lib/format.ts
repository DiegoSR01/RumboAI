import type { ScoreOut } from "./api/types";

export const DEFAULT_CENTER = { lat: 19.2925, lon: -99.6569 }; // Toluca centro

export function formatDistance(meters: number): string {
  if (meters < 950) return `${Math.max(10, Math.round(meters / 10) * 10)} m`;
  return `${(meters / 1000).toFixed(1)} km`;
}

export function formatPercent(value: number | null | undefined): string {
  return value == null ? "—" : `${Math.round(value * 100)}%`;
}

export const SCORE_COMPONENTS: ReadonlyArray<{
  key: keyof Pick<ScoreOut, "semantic" | "proximity" | "affinity" | "quality">;
  label: string;
  hint: string;
}> = [
  { key: "semantic", label: "Intención", hint: "Similitud semántica con tu búsqueda y gustos" },
  { key: "proximity", label: "Cercanía", hint: "Decae exponencialmente con la distancia" },
  { key: "affinity", label: "Afinidad", hint: "Coincidencia con tus etiquetas y presupuesto" },
  { key: "quality", label: "Calidad", hint: "Valoraciones de la comunidad y ficha completa" },
];

export const CATEGORY_ICON: Record<string, string> = {
  restaurant: "🍽️",
  cafe: "☕",
  bar: "🍸",
  museum: "🏛️",
  gallery: "🖼️",
  attraction: "📍",
  park: "🌳",
};

export function categoryIcon(category: string): string {
  return CATEGORY_ICON[category] ?? "📍";
}

export function toggle<T>(list: readonly T[], value: T): T[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}
