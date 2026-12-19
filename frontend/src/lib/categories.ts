import {
  Coffee,
  Drama,
  Landmark,
  MapPin,
  Martini,
  Palette,
  ShoppingBasket,
  Trees,
  UtensilsCrossed,
  type LucideIcon,
} from "lucide-react";

export interface CategoryStyle {
  label: string;
  short: string;
  icon: LucideIcon;
  /** Tinte de la miniatura cuando el lugar no tiene foto. */
  tint: string;
}

export const CATEGORIES: Record<string, CategoryStyle> = {
  restaurant: { label: "Restaurante", short: "Comer", icon: UtensilsCrossed, tint: "#fde7d9" },
  cafe: { label: "Cafetería", short: "Café", icon: Coffee, tint: "#efe4d6" },
  bar: { label: "Bar", short: "Bares", icon: Martini, tint: "#e9e1f7" },
  museum: { label: "Museo", short: "Museos", icon: Landmark, tint: "#e1eaf7" },
  gallery: { label: "Galería", short: "Arte", icon: Palette, tint: "#f7e1ea" },
  entertainment: { label: "Teatro y cine", short: "Espectáculos", icon: Drama, tint: "#f5e3f2" },
  market: { label: "Mercado", short: "Mercados", icon: ShoppingBasket, tint: "#fbf0cf" },
  attraction: { label: "Atracción", short: "Atracciones", icon: MapPin, tint: "#dff1f4" },
  park: { label: "Parque o naturaleza", short: "Naturaleza", icon: Trees, tint: "#dcf1e4" },
};

export const CATEGORY_ORDER = [
  "restaurant",
  "cafe",
  "bar",
  "museum",
  "gallery",
  "attraction",
  "park",
  "market",
  "entertainment",
] as const;

export function categoryStyle(category: string): CategoryStyle {
  return CATEGORIES[category] ?? { label: "Lugar", short: "Lugares", icon: MapPin, tint: "#e8edf2" };
}
