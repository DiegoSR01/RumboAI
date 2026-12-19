import type { Category } from "./api/types";

/** Planes listos para tocar: una intención en lenguaje natural + categorías sugeridas. */
export interface Experience {
  id: string;
  title: string;
  hint: string;
  query: string;
  glyph: string;
  categories?: Category[];
}

export const EXPERIENCES: Experience[] = [
  { id: "work", title: "Café para trabajar", hint: "Wifi, mesas y buen espresso", query: "café tranquilo para trabajar con wifi", glyph: "☕" },
  { id: "date", title: "Una cita", hint: "Cena o tragos con ambiente", query: "cita romántica cena con terraza", glyph: "🕯️" },
  { id: "culture", title: "Ruta cultural", hint: "Museos, arte e historia", query: "museos de arte e historia", glyph: "🏛️" },
  { id: "local", title: "Sabor local", hint: "Lo típico, lo de aquí", query: "comida típica local tradicional", glyph: "🌮" },
  { id: "night", title: "Salir de noche", hint: "Bares, mezcal y música", query: "bares para salir de noche", glyph: "🍸" },
  { id: "family", title: "En familia", hint: "Parques y planes para niños", query: "plan en familia con niños parque", glyph: "🎈" },
  { id: "outdoors", title: "Aire libre", hint: "Parques, jardines, miradores", query: "parques naturaleza mirador aire libre", glyph: "🌿" },
  { id: "sweet", title: "Antojo dulce", hint: "Postres, pan y helado", query: "postres pastel helado panadería", glyph: "🍰" },
];
