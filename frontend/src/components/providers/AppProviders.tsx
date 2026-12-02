"use client";

import type { Session } from "@supabase/supabase-js";
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { createApiClient, type ApiClient } from "@/lib/api/client";
import { authEnabled, supabase } from "@/lib/supabase";

interface AuthState {
  enabled: boolean;
  ready: boolean;
  session: Session | null;
  email: string | null;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);
const ApiContext = createContext<ApiClient | null>(null);

export function AppProviders({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(!authEnabled);

  useEffect(() => {
    if (!supabase) return;
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setReady(true);
    });
    const { data } = supabase.auth.onAuthStateChange((_event, next) => setSession(next));
    return () => data.subscription.unsubscribe();
  }, []);

  const api = useMemo(
    () =>
      createApiClient(async () => {
        if (!supabase) return null;
        const { data } = await supabase.auth.getSession(); // refresca el token si expiró
        return data.session?.access_token ?? null;
      }),
    [],
  );

  const auth = useMemo<AuthState>(
    () => ({
      enabled: authEnabled,
      ready,
      session,
      email: session?.user.email ?? null,
      signOut: async () => {
        await supabase?.auth.signOut();
      },
    }),
    [ready, session],
  );

  return (
    <AuthContext.Provider value={auth}>
      <ApiContext.Provider value={api}>{children}</ApiContext.Provider>
    </AuthContext.Provider>
  );
}

function required<T>(value: T | null, name: string): T {
  if (value === null) throw new Error(`${name} debe usarse dentro de <AppProviders>`);
  return value;
}

export const useAuth = () => required(useContext(AuthContext), "useAuth");
export const useApi = () => required(useContext(ApiContext), "useApi");
