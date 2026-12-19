"use client";

import { Heart, Navigation, Trash2 } from "lucide-react";
import Link from "next/link";

import { PlaceThumb } from "@/components/explore/PlaceThumb";
import { useSaved } from "@/hooks/useLocalData";
import { categoryStyle } from "@/lib/categories";
import { directionsUrl } from "@/lib/format";

function exploreLink(lat: number, lon: number, name: string) {
  return `/?${new URLSearchParams({ at: `${lat.toFixed(5)},${lon.toFixed(5)}`, in: name, r: "1000" })}`;
}

export default function SavedPage() {
  const { saved, remove } = useSaved();

  return (
    <div className="mx-auto max-w-3xl px-5 py-10">
      <h1 className="font-display text-4xl font-bold tracking-[-0.025em]">Guardados</h1>
      <p className="mt-2 text-ink-soft">
        Los lugares que marcas con el corazón se quedan en este navegador, sin necesidad de cuenta.
      </p>

      {saved.length === 0 ? (
        <div className="mt-10 flex flex-col items-center rounded-3xl bg-surface px-6 py-14 text-center">
          <Heart className="size-9 text-muted" aria-hidden />
          <p className="mt-4 font-display text-xl font-semibold">Todavía no guardas ningún lugar</p>
          <p className="mt-1 max-w-sm text-sm text-muted">Toca el corazón en cualquier resultado para tenerlo a mano aquí.</p>
          <Link href="/" className="mt-6 rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-white hover:bg-ink-soft">
            Explorar lugares
          </Link>
        </div>
      ) : (
        <ul className="mt-8 grid gap-4 sm:grid-cols-2">
          {saved.map((p) => (
            <li key={p.id} className="flex flex-col overflow-hidden rounded-3xl border border-line bg-surface">
              <Link href={exploreLink(p.lat, p.lon, p.name)} className="block">
                <PlaceThumb image={p.image} category={p.category} name={p.name} className="h-36 w-full" iconSize="size-10" />
              </Link>
              <div className="flex flex-1 flex-col p-4">
                <p className="text-xs text-muted">
                  {categoryStyle(p.category).label}
                  {p.areaLabel ? ` en ${p.areaLabel.split(",")[0]}` : ""}
                </p>
                <Link href={exploreLink(p.lat, p.lon, p.name)} className="font-display text-lg font-semibold leading-tight hover:underline">
                  {p.name}
                </Link>
                {p.address && <p className="mt-1 text-sm text-ink-soft">{p.address}</p>}
                <div className="mt-auto flex gap-2 pt-4">
                  <a
                    href={directionsUrl(p.lat, p.lon)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex flex-1 items-center justify-center gap-1.5 rounded-full bg-ink py-2 text-sm font-semibold text-white hover:bg-ink-soft"
                  >
                    <Navigation className="size-4" aria-hidden />
                    Cómo llegar
                  </a>
                  <button
                    type="button"
                    onClick={() => remove(p.id)}
                    className="flex items-center gap-1.5 rounded-full border border-line px-3.5 py-2 text-sm text-ink-soft hover:border-closed hover:text-closed"
                    aria-label={`Quitar ${p.name} de guardados`}
                  >
                    <Trash2 className="size-4" aria-hidden />
                    Quitar
                  </button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
