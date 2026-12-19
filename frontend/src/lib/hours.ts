/** Presentación legible de `opening_hours` de OSM (sólo para mostrar; la evaluación vive en el backend). */
const DAYS: Record<string, string> = {
  Mo: "Lun",
  Tu: "Mar",
  We: "Mié",
  Th: "Jue",
  Fr: "Vie",
  Sa: "Sáb",
  Su: "Dom",
  PH: "Festivos",
};

export interface HoursRow {
  days: string;
  hours: string;
}

export function humanizeHours(spec: string | null | undefined): HoursRow[] {
  if (!spec) return [];
  if (spec.trim() === "24/7") return [{ days: "Todos los días", hours: "Abierto 24 horas" }];
  return spec
    .split(";")
    .map((rule) => rule.trim())
    .filter(Boolean)
    .map((rule) => {
      const match = rule.match(/^((?:Mo|Tu|We|Th|Fr|Sa|Su|PH)(?:[-,](?:Mo|Tu|We|Th|Fr|Sa|Su|PH))*)\s+(.*)$/);
      const days = match ? match[1]! : "Todos los días";
      const rest = match ? match[2]! : rule;
      const prettyDays = days.replace(/Mo|Tu|We|Th|Fr|Sa|Su|PH/g, (d) => DAYS[d] ?? d).replace(/-/g, "–").replace(/,/g, ", ");
      const hours = /^(off|closed)$/i.test(rest) ? "Cerrado" : rest.replace(/-/g, "–").replace(/,/g, ", ");
      return { days: prettyDays, hours };
    });
}
