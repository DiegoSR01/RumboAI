"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { supabase } from "@/lib/supabase";

type Mode = "signin" | "signup";

/** RF-01: correo/contraseña + OAuth (GitHub, Google) mediante Supabase Auth. */
export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!supabase) {
    return <p className="mx-auto mt-16 max-w-md text-center text-sm text-muted">Supabase Auth no está configurado.</p>;
  }
  const auth = supabase.auth;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    const { error } =
      mode === "signin"
        ? await auth.signInWithPassword({ email, password })
        : await auth.signUp({ email, password, options: { emailRedirectTo: `${location.origin}/onboarding` } });
    setBusy(false);
    if (error) return setMessage(error.message);
    if (mode === "signup") return setMessage("Revisa tu correo para confirmar la cuenta.");
    router.push("/");
  }

  async function oauth(provider: "github" | "google") {
    const { error } = await auth.signInWithOAuth({ provider, options: { redirectTo: `${location.origin}/` } });
    if (error) setMessage(error.message);
  }

  const input = "w-full rounded-lg border border-line bg-card px-3 py-2 text-sm outline-none focus:border-accent";
  return (
    <div className="mx-auto mt-12 max-w-sm space-y-6 rounded-2xl bg-card p-6 shadow-sm">
      <h1 className="text-xl font-bold">{mode === "signin" ? "Inicia sesión" : "Crea tu cuenta"}</h1>
      <div className="grid gap-2">
        <button onClick={() => void oauth("github")} className="rounded-lg border border-line py-2 text-sm hover:border-ink/40">
          Continuar con GitHub
        </button>
        <button onClick={() => void oauth("google")} className="rounded-lg border border-line py-2 text-sm hover:border-ink/40">
          Continuar con Google
        </button>
      </div>
      <form onSubmit={submit} className="space-y-3">
        <input className={input} type="email" required autoComplete="email" placeholder="correo@ejemplo.com" value={email} onChange={(e) => setEmail(e.target.value)} />
        <input
          className={input}
          type="password"
          required
          minLength={8}
          autoComplete={mode === "signin" ? "current-password" : "new-password"}
          placeholder="Contraseña (mín. 8 caracteres)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <button disabled={busy} className="w-full rounded-lg bg-accent py-2 text-sm font-semibold text-white disabled:opacity-60">
          {busy ? "Un momento…" : mode === "signin" ? "Entrar" : "Registrarme"}
        </button>
      </form>
      {message && <p className="text-sm text-accent" role="alert">{message}</p>}
      <button onClick={() => setMode(mode === "signin" ? "signup" : "signin")} className="text-sm text-muted underline">
        {mode === "signin" ? "¿No tienes cuenta? Regístrate" : "¿Ya tienes cuenta? Inicia sesión"}
      </button>
    </div>
  );
}
