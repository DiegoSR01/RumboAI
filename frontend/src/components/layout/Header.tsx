"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "@/components/providers/AppProviders";

const LINKS = [
  { href: "/", label: "Explorar" },
  { href: "/onboarding", label: "Mis gustos", auth: true },
  { href: "/collections", label: "Colecciones", auth: true },
];

export function Header() {
  const pathname = usePathname();
  const { enabled, session, email, signOut } = useAuth();

  return (
    <header className="sticky top-0 z-[1000] border-b border-line bg-sand/90 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-screen-2xl items-center gap-6 px-4">
        <Link href="/" className="flex items-center gap-2 font-bold tracking-tight">
          <span className="grid size-8 place-items-center rounded-lg bg-ink text-white">R</span>
          <span>
            Rumbo<span className="text-accent">AI</span>
          </span>
        </Link>
        <nav className="flex gap-4 text-sm">
          {LINKS.filter((l) => !l.auth || session).map((l) => (
            <Link
              key={l.href}
              href={l.href}
              className={pathname === l.href ? "font-semibold text-ink" : "text-muted hover:text-ink"}
            >
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto text-sm">
          {enabled &&
            (session ? (
              <div className="flex items-center gap-3">
                <span className="hidden text-muted sm:inline">{email}</span>
                <button onClick={() => void signOut()} className="rounded-lg border border-line px-3 py-1 hover:border-ink/40">
                  Salir
                </button>
              </div>
            ) : (
              <Link href="/login" className="rounded-lg bg-ink px-3 py-1.5 text-white">
                Iniciar sesión
              </Link>
            ))}
        </div>
      </div>
    </header>
  );
}
