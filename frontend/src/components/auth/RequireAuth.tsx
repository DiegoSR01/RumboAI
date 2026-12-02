"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { useAuth } from "@/components/providers/AppProviders";

export function RequireAuth({ children }: { children: ReactNode }) {
  const { enabled, ready, session } = useAuth();
  if (!enabled) {
    return (
      <Notice>
        La autenticación no está configurada. Define <code>NEXT_PUBLIC_SUPABASE_URL</code> y{" "}
        <code>NEXT_PUBLIC_SUPABASE_ANON_KEY</code> para habilitar perfiles y colecciones.
      </Notice>
    );
  }
  if (!ready) return <Notice>Cargando…</Notice>;
  if (!session) {
    return (
      <Notice>
        <Link href="/login" className="font-semibold text-accent underline">Inicia sesión</Link> para continuar.
      </Notice>
    );
  }
  return <>{children}</>;
}

function Notice({ children }: { children: ReactNode }) {
  return <div className="mx-auto mt-16 max-w-md rounded-xl bg-card p-6 text-center text-sm text-muted shadow-sm">{children}</div>;
}
