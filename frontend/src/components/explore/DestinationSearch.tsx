"use client";

import { Loader2, LocateFixed, MapPin } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import { useApi } from "@/components/providers/AppProviders";
import type { Destination } from "@/hooks/useExplore";
import type { GeoPlace } from "@/lib/api/types";

interface Props {
  destination: Destination;
  onPick: (dest: Destination, radiusM?: number) => void;
}

type GpsState = "idle" | "locating" | "denied" | "error";

/** Destino en cualquier parte del mundo, con autocompletado y "mi ubicación". */
export function DestinationSearch({ destination, onPick }: Props) {
  const api = useApi();
  const listId = useId();
  const [text, setText] = useState(destination.label);
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<GeoPlace[]>([]);
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState(-1);
  const [gps, setGps] = useState<GpsState>("idle");
  const wrap = useRef<HTMLDivElement>(null);
  const [typed, setTyped] = useState(false);
  const [shownLabel, setShownLabel] = useState(destination.label);

  // Refleja el destino actual cuando cambia desde fuera (mapa, enlace, GPS).
  if (shownLabel !== destination.label) {
    setShownLabel(destination.label);
    setText(destination.label);
    setTyped(false);
    setGps("idle");
  }

  useEffect(() => {
    if (!typed || text.trim().length < 2) return;
    const ctrl = new AbortController();
    const t = window.setTimeout(() => {
      setLoading(true);
      api
        .geoSearch(text, destination, ctrl.signal)
        .then((r) => {
          setResults(r);
          setActive(r.length ? 0 : -1);
        })
        .catch(() => setResults([]))
        .finally(() => setLoading(false));
    }, 280);
    return () => {
      ctrl.abort();
      window.clearTimeout(t);
    };
  }, [text, typed, api, destination]);

  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (wrap.current && !wrap.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  function choose(place: GeoPlace) {
    setOpen(false);
    setTyped(false);
    onPick({ lat: place.lat, lon: place.lon, label: place.name, source: "search" }, place.radius_m);
  }

  function locate() {
    setOpen(false);
    if (!("geolocation" in navigator)) return setGps("error");
    setGps("locating");
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        setGps("idle");
        let label = "Tu ubicación";
        try {
          const place = await api.geoReverse(coords.latitude, coords.longitude);
          label = `${place.name} (tu ubicación)`;
        } catch {
          /* sin nombre: basta con "Cerca de ti" */
        }
        onPick({ lat: coords.latitude, lon: coords.longitude, label, source: "gps" }, 2_000);
      },
      (err) => setGps(err.code === err.PERMISSION_DENIED ? "denied" : "error"),
      { enableHighAccuracy: true, timeout: 12_000, maximumAge: 60_000 },
    );
  }

  const noMatches = typed && !loading && text.trim().length >= 2 && results.length === 0;
  const showList = open;
  return (
    <div ref={wrap} className="relative min-w-0 flex-1 md:min-w-[230px]">
      <label htmlFor={`${listId}-input`} className="sr-only">
        Destino
      </label>
      <div className="flex items-center gap-2 px-4">
        <MapPin className="size-4 shrink-0 text-ink" aria-hidden />
        <input
          id={`${listId}-input`}
          role="combobox"
          aria-expanded={showList}
          aria-controls={listId}
          aria-autocomplete="list"
          autoComplete="off"
          value={text}
          placeholder="¿A dónde vas? Ciudad, barrio o lugar"
          onFocus={(e) => {
            setOpen(true);
            e.currentTarget.select();
          }}
          onChange={(e) => {
            setTyped(true);
            setText(e.target.value);
            setOpen(true);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setActive((i) => Math.min(i + 1, results.length - 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setActive((i) => Math.max(i - 1, 0));
            } else if (e.key === "Enter" && results[active]) {
              e.preventDefault();
              choose(results[active]!);
            } else if (e.key === "Escape") {
              setOpen(false);
              setTyped(false);
              setText(destination.label);
            }
          }}
          className="h-12 min-w-0 flex-1 bg-transparent text-[15px] font-medium text-ink outline-none placeholder:font-normal placeholder:text-muted"
        />
        {loading && <Loader2 className="size-4 animate-spin text-muted" aria-label="Buscando destinos" />}
      </div>

      {showList && (
        <ul
          id={listId}
          role="listbox"
          className="absolute left-0 right-0 top-[calc(100%+8px)] z-[1200] overflow-hidden rounded-2xl border border-line bg-surface py-1.5 shadow-[0_16px_40px_rgb(22_36_58_/_0.18)]"
        >
          <li>
            <button
              type="button"
              onClick={locate}
              className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-sm hover:bg-paper"
            >
              <LocateFixed className="size-4 text-[#2f6fed]" aria-hidden />
              <span className="font-medium">Usar mi ubicación actual</span>
            </button>
          </li>
          {(typed ? results : []).map((r, i) => (
            <li key={`${r.lat},${r.lon},${r.label}`} role="option" aria-selected={i === active}>
              <button
                type="button"
                onMouseEnter={() => setActive(i)}
                onClick={() => choose(r)}
                className={`flex w-full items-start gap-3 px-4 py-2.5 text-left ${i === active ? "bg-paper" : ""}`}
              >
                <MapPin className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium">{r.name}</span>
                  <span className="block truncate text-xs text-muted">{r.label}</span>
                </span>
              </button>
            </li>
          ))}
          {noMatches && (
            <li className="px-4 py-2.5 text-sm text-muted">Sin coincidencias. Prueba con el nombre de la ciudad.</li>
          )}
        </ul>
      )}

      {gps === "locating" && <p className="absolute left-4 top-full mt-1 text-xs text-muted">Buscando tu ubicación…</p>}
      {gps === "denied" && (
        <p className="absolute left-4 top-full mt-1 text-xs text-closed">
          Permite el acceso a tu ubicación en el navegador o escribe un destino.
        </p>
      )}
      {gps === "error" && (
        <p className="absolute left-4 top-full mt-1 text-xs text-closed">No pudimos obtener tu ubicación. Escribe un destino.</p>
      )}
    </div>
  );
}
