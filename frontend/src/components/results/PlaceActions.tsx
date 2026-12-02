"use client";

import Link from "next/link";
import { useState } from "react";

import { useApi, useAuth } from "@/components/providers/AppProviders";
import type { InteractionIn } from "@/lib/api/types";

const DEFAULT_COLLECTION = "Favoritos";

/** RF-08: guardar, visitado, "No me interesa" y reseña corta. Cada acción alimenta RN-04. */
export function PlaceActions({ placeId, onDismiss }: { placeId: string; onDismiss?: () => void }) {
  const api = useApi();
  const { session, enabled } = useAuth();
  const [status, setStatus] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [rating, setRating] = useState(0);
  const [text, setText] = useState("");

  if (!enabled) return null;
  if (!session) {
    return (
      <p className="text-xs text-muted">
        <Link href="/login" className="underline">Inicia sesión</Link> para guardar y mejorar tus recomendaciones.
      </p>
    );
  }

  async function run(label: string, fn: () => Promise<unknown>) {
    setBusy(true);
    setStatus(null);
    try {
      await fn();
      setStatus(label);
    } catch (e) {
      setStatus(e instanceof Error ? e.message : "No se pudo completar la acción");
    } finally {
      setBusy(false);
    }
  }

  const interact = (body: Omit<InteractionIn, "place_id">) => api.interact({ place_id: placeId, ...body });

  async function save() {
    const collections = await api.collections();
    const target =
      collections.find((c) => c.name === DEFAULT_COLLECTION) ?? (await api.createCollection(DEFAULT_COLLECTION));
    await api.addToCollection(target.id, placeId);
  }

  const btn = "rounded-lg border border-line px-2.5 py-1 text-xs hover:border-ink/40 disabled:opacity-50";
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        <button className={btn} disabled={busy} onClick={() => run("Guardado en Favoritos", save)}>
          ♡ Guardar
        </button>
        <button className={btn} disabled={busy} onClick={() => run("Marcado como visitado", () => interact({ type: "visit" }))}>
          ✓ Visitado
        </button>
        <button className={btn} disabled={busy} onClick={() => setReviewOpen((v) => !v)}>
          ★ Reseñar
        </button>
        <button
          className={`${btn} text-muted`}
          disabled={busy}
          onClick={() =>
            run("Lo verás menos durante 30 días", async () => {
              await interact({ type: "dismiss" });
              onDismiss?.();
            })
          }
        >
          ✕ No me interesa
        </button>
      </div>

      {reviewOpen && (
        <form
          className="space-y-2 rounded-lg bg-sand p-2"
          onSubmit={(e) => {
            e.preventDefault();
            void run("¡Gracias por tu reseña!", async () => {
              await interact({ type: "review", rating: rating || null, review_text: text.trim() || null });
              setReviewOpen(false);
              setText("");
            });
          }}
        >
          <div className="flex gap-1" role="radiogroup" aria-label="Calificación">
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                type="button"
                role="radio"
                aria-checked={rating === n}
                onClick={() => setRating(n)}
                className={`text-lg ${n <= rating ? "text-accent" : "text-line"}`}
              >
                ★
              </button>
            ))}
          </div>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={1000}
            rows={2}
            placeholder="¿Qué te gustó? (opcional)"
            className="w-full rounded-md border border-line bg-card p-2 text-sm"
          />
          <button type="submit" disabled={busy || (!rating && !text.trim())} className="rounded-md bg-ink px-3 py-1 text-xs text-white disabled:opacity-40">
            Enviar
          </button>
        </form>
      )}
      {status && <p className="text-xs text-teal" role="status">{status}</p>}
    </div>
  );
}
