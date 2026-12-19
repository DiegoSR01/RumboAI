"use client";

import { Check } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useCatalog } from "@/hooks/useCatalog";
import { usePreferences } from "@/hooks/useLocalData";
import type { CatalogOption as Option, Category, Preferences } from "@/lib/api/types";
import { toggle } from "@/lib/format";

type ListKey = "categories" | "cuisines" | "interests" | "dietary" | "amenities";

const SECTIONS: { key: ListKey; title: string; hint: string }[] = [
  { key: "categories", title: "Qué tipo de lugares te gustan", hint: "Les damos prioridad cuando no pides algo concreto." },
  { key: "cuisines", title: "Cocinas favoritas", hint: "Para que los restaurantes que te mostramos vayan contigo." },
  { key: "interests", title: "Lo que te interesa", hint: "Arte, historia, música, naturaleza…" },
  { key: "dietary", title: "Cómo comes", hint: "Priorizamos lugares con opciones para ti." },
  { key: "amenities", title: "Lo que necesitas", hint: "Wifi, terraza, acceso para silla de ruedas…" },
];

/** Sobrevive al remontaje del formulario tras guardar, para mostrar la confirmación. */
let savedFlash = 0;

const EMPTY: Preferences = { categories: [], cuisines: [], interests: [], dietary: [], amenities: [], ambience: "any", about: null };

function Pill({ option, active, onClick }: { option: Option; active: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`flex h-9 items-center gap-1.5 rounded-full border px-3.5 text-sm transition-colors ${
        active ? "border-ink bg-ink text-white" : "border-line bg-surface text-ink-soft hover:border-ink/30"
      }`}
    >
      {active && <Check className="size-3.5" aria-hidden />}
      {option.label.charAt(0).toUpperCase() + option.label.slice(1)}
    </button>
  );
}

export default function PreferencesPage() {
  const [stored] = usePreferences();
  // Remonta el formulario cuando cambian los gustos guardados (p. ej. al hidratar desde el navegador).
  return <PreferencesForm key={JSON.stringify(stored)} />;
}

function PreferencesForm() {
  const { catalog, error } = useCatalog();
  const [stored, setStored] = usePreferences();
  const [draft, setDraft] = useState<Preferences>(() => ({ ...EMPTY, ...stored }));
  const [savedAt, setSavedAt] = useState<number | null>(() => (savedFlash > Date.now() - 4000 ? savedFlash : null));

  const update = (patch: Partial<Preferences>) => {
    setDraft((d) => ({ ...d, ...patch }));
    setSavedAt(null);
  };

  function save() {
    savedFlash = Date.now();
    setStored({ ...draft, about: draft.about?.trim() || null });
    setSavedAt(savedFlash);
  }

  function reset() {
    setStored(null);
    setDraft(EMPTY);
    setSavedAt(null);
  }

  return (
    <div className="mx-auto max-w-3xl px-5 py-10 pb-32">
      <h1 className="font-display text-4xl font-bold tracking-[-0.025em]">Tus gustos</h1>
      <p className="mt-2 text-ink-soft">
        Cuéntanos qué te gusta y cada búsqueda se ordenará para ti, en cualquier ciudad. Se guarda sólo en este navegador.
      </p>

      {error && <p className="mt-6 rounded-xl bg-closed-soft p-3 text-sm text-closed">No pudimos cargar las opciones: {error}</p>}
      {!catalog && !error && <div className="mt-8 h-64 animate-pulse rounded-3xl bg-line/60" />}

      {catalog && (
        <div className="mt-8 space-y-8">
          {SECTIONS.map(({ key, title, hint }) => (
            <section key={key}>
              <h2 className="font-display text-xl font-semibold">{title}</h2>
              <p className="text-sm text-muted">{hint}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {catalog[key].map((o) => {
                  const list = (draft[key] ?? []) as string[];
                  return (
                    <Pill
                      key={o.value}
                      option={o}
                      active={list.includes(o.value)}
                      onClick={() => update({ [key]: toggle(list, o.value) as Category[] & string[] })}
                    />
                  );
                })}
              </div>
            </section>
          ))}

          <section>
            <h2 className="font-display text-xl font-semibold">Ambiente</h2>
            <div className="mt-3 flex flex-wrap gap-2">
              {catalog.ambience.map((o) => (
                <Pill
                  key={o.value}
                  option={o}
                  active={(draft.ambience ?? "any") === o.value}
                  onClick={() => update({ ambience: o.value as Preferences["ambience"] })}
                />
              ))}
            </div>
          </section>

          <section>
            <label htmlFor="about" className="font-display text-xl font-semibold">
              Dilo con tus palabras
            </label>
            <p className="text-sm text-muted">Opcional. Por ejemplo: “me encanta el café de especialidad y los lugares con plantas”.</p>
            <textarea
              id="about"
              rows={3}
              maxLength={500}
              value={draft.about ?? ""}
              onChange={(e) => update({ about: e.target.value })}
              className="mt-3 w-full rounded-2xl border border-line bg-surface p-3 text-[15px] outline-none focus:border-ink"
            />
          </section>
        </div>
      )}

      <div className="fixed inset-x-0 bottom-0 z-50 border-t border-line bg-surface/95 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center gap-3 px-5 py-3">
          <button
            type="button"
            onClick={save}
            disabled={!catalog}
            className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-white hover:bg-ink-soft disabled:opacity-50"
          >
            Guardar gustos
          </button>
          {stored && (
            <button type="button" onClick={reset} className="rounded-full px-4 py-2.5 text-sm text-ink-soft hover:bg-paper">
              Borrar
            </button>
          )}
          <p className="ml-auto text-sm text-muted" aria-live="polite">
            {savedAt ? (
              <>
                Guardado.{" "}
                <Link href="/" className="font-semibold text-ink underline-offset-2 hover:underline">
                  Ver recomendaciones
                </Link>
              </>
            ) : null}
          </p>
        </div>
      </div>
    </div>
  );
}
