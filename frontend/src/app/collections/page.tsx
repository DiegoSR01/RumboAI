"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { RequireAuth } from "@/components/auth/RequireAuth";
import { useApi } from "@/components/providers/AppProviders";
import type { CollectionOut } from "@/lib/api/types";
import { categoryIcon } from "@/lib/format";

function Collections() {
  const api = useApi();
  const [collections, setCollections] = useState<CollectionOut[] | null>(null);
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(() => api.collections().then(setCollections).catch((e: Error) => setError(e.message)), [api]);
  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function act(fn: () => Promise<unknown>) {
    setError(null);
    try {
      await fn();
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Error");
    }
  }

  function create(e: FormEvent) {
    e.preventDefault();
    void act(async () => {
      await api.createCollection(name.trim());
      setName("");
    });
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <h1 className="text-2xl font-bold">Mis colecciones</h1>
      <form onSubmit={create} className="flex gap-2">
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={80}
          required
          placeholder="Nueva colección (ej. Cafés para trabajar)"
          className="flex-1 rounded-lg border border-line bg-card px-3 py-2 text-sm"
        />
        <button className="rounded-lg bg-ink px-4 text-sm text-white">Crear</button>
      </form>
      {error && <p className="text-sm text-accent" role="alert">{error}</p>}
      {collections === null && <p className="text-sm text-muted">Cargando…</p>}
      {collections?.length === 0 && (
        <p className="rounded-xl bg-card p-6 text-center text-sm text-muted">
          Aún no tienes colecciones. Usa “♡ Guardar” en cualquier recomendación.
        </p>
      )}
      {collections?.map((c) => (
        <section key={c.id} className="rounded-2xl bg-card p-4 shadow-sm">
          <header className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold">
              {c.name} <span className="text-sm font-normal text-muted">({c.places.length})</span>
            </h2>
            <button onClick={() => void act(() => api.deleteCollection(c.id))} className="text-xs text-muted hover:text-accent">
              Eliminar colección
            </button>
          </header>
          <ul className="divide-y divide-line">
            {c.places.map((p) => (
              <li key={p.id} className="flex items-center justify-between py-2 text-sm">
                <span>
                  {categoryIcon(p.category)} {p.name}
                  {p.address && <span className="ml-2 text-xs text-muted">{p.address}</span>}
                </span>
                <button onClick={() => void act(() => api.removeFromCollection(c.id, p.id))} className="text-xs text-muted hover:text-accent">
                  Quitar
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export default function CollectionsPage() {
  return (
    <RequireAuth>
      <Collections />
    </RequireAuth>
  );
}
