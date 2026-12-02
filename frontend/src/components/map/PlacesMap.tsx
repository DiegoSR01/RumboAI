"use client";

import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useMemo } from "react";
import { Circle, MapContainer, Marker, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";

import type { LatLon, RecommendationItem } from "@/lib/api/types";

interface Props {
  center: LatLon;
  radiusM: number | null;
  items: RecommendationItem[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onPickLocation: (pos: LatLon) => void;
}

const userIcon = L.divIcon({ className: "", html: '<div class="rumbo-user"></div>', iconSize: [18, 18] });

function placeIcon(rank: number, active: boolean) {
  return L.divIcon({
    className: "",
    html: `<div class="rumbo-marker${active ? " is-active" : ""}"><span>${rank}</span></div>`,
    iconSize: [34, 34],
    iconAnchor: [17, 34],
  });
}

/** RF-03: clic en el mapa = pin manual de ubicación. */
function ClickToPick({ onPick }: { onPick: (pos: LatLon) => void }) {
  useMapEvents({ click: (e) => onPick({ lat: e.latlng.lat, lon: e.latlng.lng }) });
  return null;
}

/** Ajusta la vista a los resultados cada vez que cambian. */
function FitToResults({ center, items }: { center: LatLon; items: RecommendationItem[] }) {
  const map = useMap();
  useEffect(() => {
    const points = items.map((i) => [i.place.lat, i.place.lon] as [number, number]);
    if (points.length === 0) {
      map.setView([center.lat, center.lon], map.getZoom());
      return;
    }
    map.fitBounds(L.latLngBounds([[center.lat, center.lon], ...points]), { padding: [40, 40], maxZoom: 16 });
  }, [map, center, items]);
  return null;
}

/** Centra el marcador activo cuando se selecciona desde la lista (sincronía lista ↔ mapa, RF-07). */
function FollowActive({ items, activeId }: { items: RecommendationItem[]; activeId: string | null }) {
  const map = useMap();
  useEffect(() => {
    const item = items.find((i) => i.place.id === activeId);
    if (item && !map.getBounds().contains([item.place.lat, item.place.lon])) {
      map.panTo([item.place.lat, item.place.lon]);
    }
  }, [map, items, activeId]);
  return null;
}

export default function PlacesMap({ center, radiusM, items, activeId, onSelect, onPickLocation }: Props) {
  const icons = useMemo(
    () => new Map(items.map((i) => [i.place.id, placeIcon(i.rank, i.place.id === activeId)])),
    [items, activeId],
  );

  return (
    <MapContainer center={[center.lat, center.lon]} zoom={14} className="h-full w-full" scrollWheelZoom>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ClickToPick onPick={onPickLocation} />
      <FitToResults center={center} items={items} />
      <FollowActive items={items} activeId={activeId} />
      <Marker position={[center.lat, center.lon]} icon={userIcon}>
        <Tooltip>Tu punto de búsqueda (haz clic en el mapa para moverlo)</Tooltip>
      </Marker>
      {radiusM && (
        <Circle
          center={[center.lat, center.lon]}
          radius={radiusM}
          pathOptions={{ color: "#1f7a6d", weight: 1, fillOpacity: 0.04 }}
        />
      )}
      {items.map((i) => (
        <Marker
          key={i.place.id}
          position={[i.place.lat, i.place.lon]}
          icon={icons.get(i.place.id)}
          zIndexOffset={i.place.id === activeId ? 1000 : 0}
          eventHandlers={{
            click: () => {
              onSelect(i.place.id);
              document.getElementById(`place-${i.place.id}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
            },
          }}
        >
          <Tooltip direction="top" offset={[0, -30]}>
            {i.rank}. {i.place.name}
          </Tooltip>
        </Marker>
      ))}
    </MapContainer>
  );
}
