"use client";

import { X } from "lucide-react";

import { useGuideSeen } from "@/hooks/useLocalData";

const STEPS = [
  { title: "Elige a dónde", text: "Escribe cualquier ciudad o barrio del mundo, usa tu ubicación o mueve el mapa." },
  { title: "Di qué se te antoja", text: "Con tus palabras o tocando un plan. Entendemos “tacos baratos abiertos ahora”." },
  { title: "Decide y ve", text: "Abre un lugar para ver por qué encaja, su horario y cómo llegar. Guarda tus favoritos." },
];

/** Guía de primera visita: tres pasos reales del uso, se descarta una vez. */
export function Guide() {
  const [seen, setSeen] = useGuideSeen();
  if (seen) return null;
  return (
    <section className="relative rounded-2xl bg-ink p-4 text-white" aria-labelledby="guide-title">
      <button
        type="button"
        onClick={() => setSeen(true)}
        className="absolute right-2.5 top-2.5 rounded-full p-1.5 text-white/70 hover:bg-white/10 hover:text-white"
        aria-label="Cerrar guía"
      >
        <X className="size-4" />
      </button>
      <h2 id="guide-title" className="font-display text-lg font-semibold">Así funciona Rumbo</h2>
      <ol className="mt-3 space-y-2.5">
        {STEPS.map((s, i) => (
          <li key={s.title} className="flex gap-3">
            <span className="grid size-6 shrink-0 place-items-center rounded-full bg-saffron text-xs font-bold text-ink">{i + 1}</span>
            <p className="text-sm leading-snug text-white/85">
              <span className="font-semibold text-white">{s.title}.</span> {s.text}
            </p>
          </li>
        ))}
      </ol>
      <button
        type="button"
        onClick={() => setSeen(true)}
        className="mt-4 rounded-full bg-saffron px-4 py-2 text-sm font-semibold text-ink hover:bg-saffron-deep"
      >
        Entendido
      </button>
    </section>
  );
}
