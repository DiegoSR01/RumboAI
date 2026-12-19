export function OpenBadge({ open }: { open: boolean | null | undefined }) {
  if (open == null) return null;
  return open ? (
    <span className="rounded-full bg-open-soft px-2 py-0.5 text-[11px] font-semibold text-open">Abierto</span>
  ) : (
    <span className="rounded-full bg-closed-soft px-2 py-0.5 text-[11px] font-semibold text-closed">Cerrado</span>
  );
}
