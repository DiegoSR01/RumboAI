"use client";

import { ArrowLeft, Check, EyeOff, Globe, Heart, Navigation, Phone, Share2, Star } from "lucide-react";
import { useEffect, useState } from "react";

import { useApi } from "@/components/providers/AppProviders";
import type { ExplanationOut, PlaceDetail as Detail, RecommendationItem } from "@/lib/api/types";
import { categoryStyle } from "@/lib/categories";
import { directionsUrl, formatDistance, formatPercent, osmUrl } from "@/lib/format";
import { humanizeHours } from "@/lib/hours";

import { OpenBadge } from "./OpenBadge";
import { PlaceThumb } from "./PlaceThumb";

interface Props {
  item: RecommendationItem;
  explanation?: ExplanationOut;
  saved: boolean;
  onBack: () => void;
  onToggleSave: () => void;
  onHide: () => void;
}

const SCORE_PARTS = [
  { key: "semantic", label: "Coincide con lo que buscas" },
  { key: "proximity", label: "Cercanía" },
  { key: "affinity", label: "Afinidad con tus gustos" },
  { key: "quality", label: "Información y reseñas" },
] as const;

export function PlaceDetail({ item, explanation, saved, onBack, onToggleSave, onHide }: Props) {
  const api = useApi();
  const { place, score } = item;
  const [detail, setDetail] = useState<Detail | null>(null);
  const [shared, setShared] = useState(false);
  const style = categoryStyle(place.category);
  const why = explanation?.text ?? item.explanation?.text;
  const hours = humanizeHours(place.opening_hours);
  const features = place.tags.filter((t) => !item.matched_tags.some((m) => m.tag === t.tag));

  useEffect(() => {
    let alive = true;
    api
      .place(place.id)
      .then((d) => alive && setDetail(d))
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [api, place.id]);

  async function share() {
    const url = `${window.location.origin}${window.location.pathname}?${new URLSearchParams({
      at: `${place.lat.toFixed(5)},${place.lon.toFixed(5)}`,
      in: place.name,
      r: "1000",
    })}`;
    const data = { title: place.name, text: `${place.name} en Rumbo`, url };
    try {
      if (navigator.share) await navigator.share(data);
      else await navigator.clipboard.writeText(url);
      setShared(true);
      window.setTimeout(() => setShared(false), 2200);
    } catch {
      /* el usuario canceló el diálogo de compartir */
    }
  }

  const action =
    "flex flex-col items-center gap-1.5 rounded-2xl border border-line bg-surface px-2 py-3 text-xs font-medium text-ink-soft transition-colors hover:border-ink/30 hover:text-ink";

  return (
    <article className="flex flex-col" aria-labelledby="place-title">
      <div className="relative">
        <PlaceThumb
          image={place.image}
          category={place.category}
          name={place.name}
          className="h-48 w-full rounded-[18px]"
          iconSize="size-14"
        />
        <button
          type="button"
          onClick={onBack}
          className="absolute left-3 top-3 flex h-9 items-center gap-1.5 rounded-full bg-surface/95 px-3 text-sm font-medium shadow-sm"
        >
          <ArrowLeft className="size-4" aria-hidden />
          Resultados
        </button>
      </div>

      <header className="mt-4">
        <p className="text-sm text-muted">{style.label}</p>
        <h2 id="place-title" className="font-display text-[28px] font-bold leading-[1.1] tracking-[-0.01em]">
          {place.name}
        </h2>
        <p className="mt-2 flex flex-wrap items-center gap-2 text-sm text-ink-soft">
          <span>A {formatDistance(item.distance_m)}</span>
          <OpenBadge open={detail?.open_now ?? item.open_now} />
          {place.rating_count > 0 && (
            <span className="flex items-center gap-1">
              <Star className="size-3.5 fill-saffron-deep text-saffron-deep" aria-hidden />
              {place.avg_rating.toFixed(1)} ({place.rating_count})
            </span>
          )}
        </p>
      </header>

      <div className="mt-4 grid grid-cols-4 gap-2">
        <a href={directionsUrl(place.lat, place.lon)} target="_blank" rel="noopener noreferrer" className={`${action} !border-ink !bg-ink !text-white`}>
          <Navigation className="size-5" aria-hidden />
          Cómo llegar
        </a>
        <button type="button" onClick={onToggleSave} aria-pressed={saved} className={action}>
          <Heart className={`size-5 ${saved ? "fill-closed text-closed" : ""}`} aria-hidden />
          {saved ? "Guardado" : "Guardar"}
        </button>
        <button type="button" onClick={share} className={action}>
          {shared ? <Check className="size-5 text-open" aria-hidden /> : <Share2 className="size-5" aria-hidden />}
          {shared ? "Copiado" : "Compartir"}
        </button>
        {place.website ? (
          <a href={place.website} target="_blank" rel="noopener noreferrer" className={action}>
            <Globe className="size-5" aria-hidden />
            Sitio web
          </a>
        ) : place.phone ? (
          <a href={`tel:${place.phone}`} className={action}>
            <Phone className="size-5" aria-hidden />
            Llamar
          </a>
        ) : (
          <a href={osmUrl(place.lat, place.lon)} target="_blank" rel="noopener noreferrer" className={action}>
            <Globe className="size-5" aria-hidden />
            Ver en OSM
          </a>
        )}
      </div>

      {(why || item.matched_tags.length > 0) && (
        <section className="mt-5 rounded-2xl bg-saffron-soft p-4">
          <h3 className="font-display text-base font-semibold">Por qué te lo recomendamos</h3>
          {why && <p className="mt-1.5 text-sm leading-relaxed text-ink-soft">{why}</p>}
          {item.matched_tags.length > 0 && (
            <ul className="mt-3 flex flex-wrap gap-1.5">
              {item.matched_tags.map((t) => (
                <li key={t.tag} className="rounded-full bg-surface px-2.5 py-1 text-xs font-medium">
                  {t.label}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {place.description && (
        <p className="mt-5 text-[15px] leading-relaxed text-ink-soft">{place.description}</p>
      )}

      <section className="mt-5 space-y-3 text-sm">
        {place.address && (
          <div>
            <h3 className="font-semibold">Dirección</h3>
            <p className="text-ink-soft">{place.address}</p>
          </div>
        )}
        {hours.length > 0 && (
          <div>
            <h3 className="font-semibold">Horario</h3>
            <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-4 gap-y-0.5 text-ink-soft">
              {hours.map((h) => (
                <div key={`${h.days}${h.hours}`} className="contents">
                  <dt>{h.days}</dt>
                  <dd>{h.hours}</dd>
                </div>
              ))}
            </dl>
          </div>
        )}
        {place.phone && place.website && (
          <div>
            <h3 className="font-semibold">Teléfono</h3>
            <a href={`tel:${place.phone}`} className="text-ink-soft underline-offset-2 hover:underline">
              {place.phone}
            </a>
          </div>
        )}
        {features.length > 0 && (
          <div>
            <h3 className="font-semibold">Lo que ofrece</h3>
            <ul className="mt-1.5 flex flex-wrap gap-1.5">
              {features.map((t) => (
                <li key={t.tag} className="rounded-full border border-line px-2.5 py-1 text-xs text-ink-soft">
                  {t.label}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {detail && detail.reviews.length > 0 && (
        <section className="mt-5">
          <h3 className="text-sm font-semibold">Opiniones</h3>
          <ul className="mt-2 space-y-2">
            {detail.reviews.map((r) => (
              <li key={r.created_at} className="rounded-xl bg-paper p-3 text-sm text-ink-soft">
                {r.rating && <span className="mr-1 font-semibold text-ink">{r.rating}★</span>}
                {r.text}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-6 rounded-2xl border border-line p-4">
        <h3 className="text-sm font-semibold">Cómo lo elegimos</h3>
        <p className="mt-0.5 text-xs text-muted">
          Encaja en un {formatPercent(score.total)} con tu búsqueda. Así se reparte:
        </p>
        <dl className="mt-3 space-y-2.5">
          {SCORE_PARTS.map(({ key, label }) => {
            const v = score[key];
            return (
              <div key={key}>
                <dt className="flex justify-between text-xs text-ink-soft">
                  <span>{label}</span>
                  <span className="font-medium">{v == null ? "no aplica" : formatPercent(v)}</span>
                </dt>
                <dd className="mt-1 h-1.5 overflow-hidden rounded-full bg-line">
                  <div className="h-full rounded-full bg-ink" style={{ width: `${Math.round((v ?? 0) * 100)}%` }} />
                </dd>
              </div>
            );
          })}
        </dl>
      </section>

      <button
        type="button"
        onClick={onHide}
        className="mt-4 flex items-center justify-center gap-2 rounded-full py-2.5 text-sm text-muted hover:bg-paper hover:text-ink"
      >
        <EyeOff className="size-4" aria-hidden />
        No me interesa: ocultar este lugar
      </button>
      <p className="mt-2 text-center text-[11px] text-muted">
        Datos de OpenStreetMap{place.image ? " e imagen de Wikimedia Commons" : ""}.
      </p>
    </article>
  );
}
