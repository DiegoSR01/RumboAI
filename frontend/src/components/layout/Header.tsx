"use client";

import { Compass, Heart, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "@/components/providers/AppProviders";
import { useSaved } from "@/hooks/useLocalData";

export function Header() {
  const pathname = usePathname();
  const { enabled, session, signOut } = useAuth();
  const { saved } = useSaved();

  const link = (href: string, active: boolean) =>
    `flex h-9 items-center gap-1.5 rounded-full px-3 text-sm transition-colors ${
      active ? "bg-ink text-white" : "text-ink-soft hover:bg-surface hover:text-ink"
    }`;

  return (
    <header className="relative z-[1100] border-b border-line bg-paper/95 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-[1600px] items-center gap-3 px-4">
        <Link href="/" className="flex items-center gap-2" aria-label="Rumbo, inicio">
          <span className="grid size-8 place-items-center rounded-[10px] bg-ink">
            <Compass className="size-[18px] text-saffron" strokeWidth={2.25} />
          </span>
          <span className="font-display text-xl font-bold tracking-[-0.02em]">rumbo</span>
        </Link>
        <nav className="ml-auto flex items-center gap-1" aria-label="Principal">
          <Link href="/" className={link("/", pathname === "/")}>
            Explorar
          </Link>
          <Link href="/guardados" className={link("/guardados", pathname === "/guardados")}>
            <Heart className="size-4" aria-hidden />
            <span className="hidden sm:inline">Guardados</span>
            {saved.length > 0 && (
              <span className="rounded-full bg-saffron px-1.5 text-[11px] font-bold leading-5 text-ink">{saved.length}</span>
            )}
          </Link>
          <Link href="/gustos" className={link("/gustos", pathname === "/gustos")}>
            <SlidersHorizontal className="size-4" aria-hidden />
            <span className="hidden sm:inline">Tus gustos</span>
          </Link>
          {enabled &&
            (session ? (
              <button type="button" onClick={() => void signOut()} className={link("", false)}>
                Salir
              </button>
            ) : (
              <Link href="/login" className={link("/login", pathname === "/login")}>
                Entrar
              </Link>
            ))}
        </nav>
      </div>
    </header>
  );
}
