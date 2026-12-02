"use client";

import { useEffect, useState } from "react";

import { useApi } from "@/components/providers/AppProviders";
import type { Catalog } from "@/lib/api/types";

let cached: Catalog | null = null; // el catálogo es estático: una petición por sesión

export function useCatalog() {
  const api = useApi();
  const [catalog, setCatalog] = useState<Catalog | null>(cached);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cached) return;
    api
      .catalog()
      .then((c) => {
        cached = c;
        setCatalog(c);
      })
      .catch((e: Error) => setError(e.message));
  }, [api]);

  return { catalog, error };
}
