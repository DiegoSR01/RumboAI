/** Aparece sólo cuando una zona nueva se está explorando por primera vez (tarda unos segundos). */
export function ExploringOverlay({ label }: { label: string }) {
  return (
    <div className="pointer-events-none absolute inset-0 z-[900] grid place-items-center bg-paper/55 backdrop-blur-[2px] lg:pl-[460px]" role="status" aria-live="polite">
      <div className="flex max-w-xs flex-col items-center gap-3 rounded-3xl bg-surface px-7 py-6 text-center shadow-[0_20px_50px_rgb(22_36_58_/_0.2)]">
        <svg viewBox="0 0 64 64" className="size-16" aria-hidden>
          <circle cx="32" cy="32" r="29" fill="none" stroke="#16243a" strokeWidth="3" />
          <circle cx="32" cy="32" r="22" fill="none" stroke="#e2e7ee" strokeWidth="1.5" strokeDasharray="2 4" />
          <g className="compass-needle">
            <path d="M32 9 L38 32 L32 55 L26 32 Z" fill="#16243a" />
            <path d="M32 9 L38 32 L26 32 Z" fill="#ffc23d" />
          </g>
          <circle cx="32" cy="32" r="3.5" fill="#fff" stroke="#16243a" strokeWidth="2" />
        </svg>
        <p className="font-display text-lg font-semibold leading-tight">Explorando {label}</p>
        <p className="text-sm text-muted">Es la primera vez que alguien busca aquí. Estamos leyendo los lugares de OpenStreetMap; tarda unos segundos.</p>
      </div>
    </div>
  );
}
