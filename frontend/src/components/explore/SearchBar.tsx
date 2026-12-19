"use client";

import { Search, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";

import type { Destination } from "@/hooks/useExplore";

import { DestinationSearch } from "./DestinationSearch";

interface Props {
  destination: Destination;
  query: string;
  busy: boolean;
  onDestination: (dest: Destination, radiusM?: number) => void;
  onQuery: (query: string) => void;
}

/** Barra principal: dónde (cualquier lugar del mundo) + qué se te antoja (lenguaje natural). */
export function SearchBar({ destination, query, busy, onDestination, onQuery }: Props) {
  const [text, setText] = useState(query);
  const [shownQuery, setShownQuery] = useState(query);
  if (shownQuery !== query) {
    setShownQuery(query);
    setText(query);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    onQuery(text);
  }

  return (
    <form
      onSubmit={submit}
      role="search"
      className="flex w-full flex-col divide-y divide-line rounded-[22px] border border-line bg-surface shadow-[0_10px_30px_rgb(22_36_58_/_0.12)] md:flex-row md:items-center md:divide-x md:divide-y-0"
    >
      <DestinationSearch destination={destination} onPick={onDestination} />
      <div className="flex min-w-0 flex-[1.3] items-center gap-2 py-1 pl-4 pr-1.5">
        <Sparkles className="size-4 shrink-0 text-saffron-deep" aria-hidden />
        <label htmlFor="intent" className="sr-only">
          ¿Qué se te antoja?
        </label>
        <input
          id="intent"
          value={text}
          maxLength={300}
          onChange={(e) => setText(e.target.value)}
          placeholder="¿Qué se te antoja? “tacos de madrugada”, “museo para ir con niños”"
          className="h-11 min-w-0 flex-1 bg-transparent text-[15px] text-ink outline-none placeholder:text-muted"
        />
        <button
          type="submit"
          disabled={busy}
          className="flex h-10 items-center gap-2 rounded-full bg-ink px-4 text-sm font-semibold text-white transition-colors hover:bg-ink-soft disabled:opacity-60"
        >
          <Search className="size-4" aria-hidden />
          <span className="hidden sm:inline">Buscar</span>
        </button>
      </div>
    </form>
  );
}
