"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { RequireAuth } from "@/components/auth/RequireAuth";
import { useApi } from "@/components/providers/AppProviders";
import { Chip } from "@/components/ui/Chip";
import { useCatalog } from "@/hooks/useCatalog";
import type { CatalogOption, Preferences } from "@/lib/api/types";
import { formatDistance, toggle } from "@/lib/format";

type ListKey = "categories" | "cuisines" | "interests" | "dietary" | "amenities";

const EMPTY: Preferences = {
  categories: [],
  cuisines: [],
  interests: [],
  dietary: [],
  amenities: [],
  ambience: "any",
  budget: null,
  radius_m: 5000,
  about: null,
};

const SECTIONS: ReadonlyArray<{ key: ListKey; title: string; hint: string }> = [
  { key: "categories", title: "¿Qué lugares disfrutas?", hint: "Elige todos los que quieras" },
  { key: "interests", title: "Tus intereses", hint: "Nos ayudan a entender el porqué" },
  { key: "cuisines", title: "Cocinas favoritas", hint: "Opcional" },
  { key: "dietary", title: "Restricciones alimentarias", hint: "Se priorizan lugares que las cumplan" },
  { key: "amenities", title: "Imprescindibles", hint: "Wifi, terraza, accesibilidad…" },
];

/** RF-02: gustos explícitos → vector de preferencias del usuario. */
function Onboarding() {
  const api = useApi();
  const router = useRouter();
  const { catalog } = useCatalog();
  const [prefs, setPrefs] = useState<Preferences>(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.profile().then((p) => setPrefs({ ...EMPTY, ...p.preferences })).catch(() => undefined);
  }, [api]);

  if (!catalog) return <p className="mt-16 text-center text-sm text-muted">Cargando opciones…</p>;

  const list = (key: ListKey) => (prefs[key] ?? []) as string[];
  const options: Record<ListKey, CatalogOption[]> = {
    categories: catalog.categories,
    cuisines: catalog.cuisines,
    interests: catalog.interests,
    dietary: catalog.dietary,
    amenities: catalog.amenities,
  };

  async function save() {
    setSaving(true);
    setError(null);
    try {
      await api.saveProfile(prefs);
      router.push("/");
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo guardar");
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8 p-6">
      <header>
        <h1 className="text-2xl font-bold">Cuéntanos tus gustos</h1>
        <p className="text-sm text-muted">
          Usamos tus respuestas para personalizar el ranking. Después aprenderemos de lo que guardes, visites y califiques.
        </p>
      </header>

      {SECTIONS.map(({ key, title, hint }) => (
        <section key={key}>
          <h2 className="font-semibold">{title}</h2>
          <p className="mb-2 text-xs text-muted">{hint}</p>
          <div className="flex flex-wrap gap-1.5">
            {options[key].map((o) => (
              <Chip
                key={o.value}
                active={list(key).includes(o.value)}
                onClick={() => setPrefs({ ...prefs, [key]: toggle(list(key), o.value) })}
              >
                {o.label}
              </Chip>
            ))}
          </div>
        </section>
      ))}

      <section className="grid gap-6 sm:grid-cols-2">
        <div>
          <h2 className="mb-2 font-semibold">Ambiente</h2>
          <div className="flex flex-wrap gap-1.5">
            {[{ value: "any", label: "Me da igual" }, ...catalog.ambience].map((o) => (
              <Chip
                key={o.value}
                active={prefs.ambience === o.value}
                onClick={() => setPrefs({ ...prefs, ambience: o.value as Preferences["ambience"] })}
              >
                {o.label}
              </Chip>
            ))}
          </div>
        </div>
        <div>
          <h2 className="mb-2 font-semibold">Presupuesto habitual</h2>
          <div className="flex gap-1.5">
            {catalog.budgets.map((b) => (
              <Chip
                key={b.value}
                active={prefs.budget === b.value}
                onClick={() => setPrefs({ ...prefs, budget: prefs.budget === b.value ? null : (b.value as Preferences["budget"]) })}
              >
                {b.label}
              </Chip>
            ))}
          </div>
        </div>
      </section>

      <section>
        <h2 className="mb-1 flex justify-between font-semibold">
          <span>Distancia máxima habitual</span>
          <span className="text-sm font-normal text-muted">{formatDistance(prefs.radius_m ?? 5000)}</span>
        </h2>
        <input
          type="range"
          min={500}
          max={25000}
          step={500}
          value={prefs.radius_m ?? 5000}
          onChange={(e) => setPrefs({ ...prefs, radius_m: Number(e.target.value) })}
          className="w-full accent-[var(--color-accent)]"
          aria-label="Distancia máxima"
        />
      </section>

      <section>
        <h2 className="mb-2 font-semibold">En tus palabras (opcional)</h2>
        <textarea
          value={prefs.about ?? ""}
          onChange={(e) => setPrefs({ ...prefs, about: e.target.value || null })}
          maxLength={300}
          rows={3}
          placeholder="Ej. Me encantan los cafés silenciosos donde pueda leer y los museos de historia."
          className="w-full rounded-lg border border-line bg-card p-3 text-sm"
        />
      </section>

      {error && <p className="text-sm text-accent" role="alert">{error}</p>}
      <button onClick={() => void save()} disabled={saving} className="w-full rounded-xl bg-accent py-3 font-semibold text-white disabled:opacity-60">
        {saving ? "Guardando…" : "Guardar y ver recomendaciones"}
      </button>
    </div>
  );
}

export default function OnboardingPage() {
  return (
    <RequireAuth>
      <Onboarding />
    </RequireAuth>
  );
}
