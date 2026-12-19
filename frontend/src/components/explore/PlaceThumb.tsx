"use client";

import { useState } from "react";

import { categoryStyle } from "@/lib/categories";

interface Props {
  image?: string | null;
  category: string;
  name: string;
  className?: string;
  iconSize?: string;
}

/** Foto de Wikimedia si existe; si no, un mosaico con el icono y el tono de su categoría. */
export function PlaceThumb({ image, category, name, className = "", iconSize = "size-6" }: Props) {
  const [failed, setFailed] = useState(false);
  const { icon: Icon, tint } = categoryStyle(category);
  if (image && !failed) {
    return (
      // eslint-disable-next-line @next/next/no-img-element -- imágenes externas de Wikimedia, sin optimizador
      <img
        src={image}
        alt={name}
        loading="lazy"
        onError={() => setFailed(true)}
        className={`object-cover ${className}`}
      />
    );
  }
  return (
    <div className={`grid place-items-center ${className}`} style={{ background: tint }} aria-hidden>
      <Icon className={`${iconSize} text-ink/70`} strokeWidth={1.75} />
    </div>
  );
}
