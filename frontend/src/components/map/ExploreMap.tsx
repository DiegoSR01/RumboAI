"use client";

import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useMemo, useRef } from "react";
import { Circle, MapContainer, Marker, TileLayer, Tooltip, useMap, useMapEvents, ZoomControl } from "react-leaflet";

import type { Destination } from "@/hooks/useExplore";
import type { LatLon, RecommendationItem } from "@/lib/api/types";

interface Props {
  destination: Destination;
  radiusM: number;
  items: RecommendationItem[];
  activeId: string | null;
  /** Lugar abierto en la ficha: el mapa lo trae a la vista. */
  focusId: string | null;
  onSelect: (id: string) => void;
  /** Centro del mapa cuando el usuario lo movió lejos del destino (null si sigue cerca). */
  onMoved: (center: LatLon | null) => void;
}

const youIcon = L.divIcon({ className: "", html: '<div class="you"></div>', iconSize: [16, 16] });
const destIcon = L.divIcon({ className: "", html: '<div class="dest"></div>', iconSize: [22, 22] });

function pinIcon(rank: number, active: boolean) {
  const cls = ["pin", rank <= 3 ? "is-top" : "", active ? "is-active" : ""].join(" ");
  return L.divIcon({ className: "", html: `<div class="${cls}"><span>${rank}</span></div>`, iconSize: [30, 30], iconAnchor: [15, 30] });
}

function zoomFor(radiusM: number): number {
  return radiusM <= 1_000 ? 15 : radiusM <= 3_000 ? 14 : radiusM <= 5_000 ? 13 : 12;
}

/** En escritorio el panel y la barra flotan sobre el mapa: el encuadre deja ese espacio libre. */
function framePadding(map: L.Map): L.FitBoundsOptions {
  const wide = map.getSize().x >= 1024;
  return wide
    ? { paddingTopLeft: [480, 110], paddingBottomRight: [40, 40] }
    : { paddingTopLeft: [24, 24], paddingBottomRight: [24, 24] };
}

/** Mueve la cámara sólo cuando cambia el destino o llegan resultados nuevos. */
function Camera({ destination, radiusM, items }: { destination: Destination; radiusM: number; items: RecommendationItem[] }) {
  const map = useMap();
  const key = `${destination.lat},${destination.lon}`;
  const lastKey = useRef<string>("");

  useEffect(() => {
    if (lastKey.current !== key) {
      lastKey.current = key;
      const area = L.latLng(destination.lat, destination.lon).toBounds(radiusM * 2);
      map.flyToBounds(area, { ...framePadding(map), maxZoom: zoomFor(radiusM) + 1, duration: 0.8 });
      return;
    }
    if (items.length) {
      const bounds = L.latLngBounds(items.map((i) => [i.place.lat, i.place.lon] as [number, number]));
      bounds.extend([destination.lat, destination.lon]);
      map.flyToBounds(bounds, { ...framePadding(map), maxZoom: 16, duration: 0.6 });
    }
  }, [map, key, destination.lat, destination.lon, radiusM, items]);
  return null;
}

/** Avisa sólo de movimientos hechos por la persona (arrastrar, rueda, pellizco, botones de zoom). */
function MoveWatcher({ destination, radiusM, onMoved }: { destination: Destination; radiusM: number; onMoved: (c: LatLon | null) => void }) {
  const byUser = useRef(false);
  const map = useMapEvents({
    dragstart: () => {
      byUser.current = true;
    },
    moveend: () => {
      if (!byUser.current) return;
      byUser.current = false;
      const c = map.getCenter();
      const far = map.distance(c, [destination.lat, destination.lon]) > Math.max(radiusM * 0.35, 500);
      onMoved(far ? { lat: c.lat, lon: c.lng } : null);
    },
  });
  useEffect(() => {
    const el = map.getContainer();
    const mark = () => {
      byUser.current = true;
    };
    el.addEventListener("wheel", mark, { passive: true });
    el.addEventListener("touchstart", mark, { passive: true });
    el.addEventListener("dblclick", mark);
    const zoom = el.querySelector(".leaflet-control-zoom");
    zoom?.addEventListener("click", mark);
    return () => {
      el.removeEventListener("wheel", mark);
      el.removeEventListener("touchstart", mark);
      el.removeEventListener("dblclick", mark);
      zoom?.removeEventListener("click", mark);
    };
  }, [map]);
  return null;
}

function FollowFocus({ items, focusId }: { items: RecommendationItem[]; focusId: string | null }) {
  const map = useMap();
  useEffect(() => {
    const item = items.find((i) => i.place.id === focusId);
    if (item && !map.getBounds().pad(-0.15).contains([item.place.lat, item.place.lon])) {
      map.panTo([item.place.lat, item.place.lon], { animate: true });
    }
  }, [map, items, focusId]);
  return null;
}

export default function ExploreMap({ destination, radiusM, items, activeId, focusId, onSelect, onMoved }: Props) {
  const icons = useMemo(
    () => new Map(items.map((i) => [i.place.id, pinIcon(i.rank, i.place.id === activeId)])),
    [items, activeId],
  );

  return (
    <MapContainer
      center={[destination.lat, destination.lon]}
      zoom={zoomFor(radiusM)}
      className="h-full w-full"
      zoomControl={false}
      scrollWheelZoom
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        className="rumbo-tiles"
        maxZoom={19}
      />
      <ZoomControl position="bottomright" />
      <Camera destination={destination} radiusM={radiusM} items={items} />
      <MoveWatcher destination={destination} radiusM={radiusM} onMoved={onMoved} />
      <FollowFocus items={items} focusId={focusId} />
      <Circle
        center={[destination.lat, destination.lon]}
        radius={radiusM}
        pathOptions={{ color: "#16243a", weight: 1, opacity: 0.35, fillOpacity: 0.03, dashArray: "4 6" }}
      />
      <Marker position={[destination.lat, destination.lon]} icon={destination.source === "gps" ? youIcon : destIcon} zIndexOffset={-100}>
        <Tooltip direction="top" offset={[0, -10]}>{destination.label}</Tooltip>
      </Marker>
      {items.map((i) => (
        <Marker
          key={i.place.id}
          position={[i.place.lat, i.place.lon]}
          icon={icons.get(i.place.id)}
          zIndexOffset={i.place.id === activeId ? 1000 : 100 - i.rank}
          eventHandlers={{ click: () => onSelect(i.place.id) }}
          title={`${i.rank}. ${i.place.name}`}
        >
          <Tooltip direction="top" offset={[0, -28]}>
            {i.rank}. {i.place.name}
          </Tooltip>
        </Marker>
      ))}
    </MapContainer>
  );
}
