import type { ReactNode } from "react";

interface ChipProps {
  active?: boolean;
  onClick?: () => void;
  children: ReactNode;
  tone?: "accent" | "teal";
}

export function Chip({ active = false, onClick, children, tone = "accent" }: ChipProps) {
  const activeCls =
    tone === "accent" ? "border-accent bg-accent-soft text-accent" : "border-teal bg-teal-soft text-teal";
  const base = "rounded-full border px-3 py-1 text-sm transition-colors";
  if (!onClick) {
    return <span className={`${base} ${active ? activeCls : "border-line bg-card text-muted"}`}>{children}</span>;
  }
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`${base} ${active ? activeCls : "border-line bg-card text-ink hover:border-ink/40"}`}
    >
      {children}
    </button>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-sm select-none">
      <input
        type="checkbox"
        className="size-4 accent-[var(--color-accent)]"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      {label}
    </label>
  );
}
