import type { ScoreOut } from "@/lib/api/types";
import { SCORE_COMPONENTS, formatPercent } from "@/lib/format";

/** Desglose de RN-01: transparencia sobre por qué un lugar quedó en esa posición. */
export function ScoreBreakdown({ score }: { score: ScoreOut }) {
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
      {SCORE_COMPONENTS.map(({ key, label, hint }) => {
        const value = score[key];
        return (
          <div key={key} title={hint}>
            <dt className="flex justify-between text-muted">
              <span>{label}</span>
              <span className="font-medium text-ink">{formatPercent(value)}</span>
            </dt>
            <dd className="mt-1 h-1.5 overflow-hidden rounded-full bg-line">
              <div
                className="h-full rounded-full bg-teal transition-[width]"
                style={{ width: `${Math.round((value ?? 0) * 100)}%`, opacity: value == null ? 0.25 : 1 }}
              />
            </dd>
          </div>
        );
      })}
      {score.penalty < 1 && (
        <p className="col-span-2 text-accent">Marcaste este lugar como “No me interesa” (penalizado).</p>
      )}
    </dl>
  );
}
