import { describe, expect, it } from "vitest";

import { humanizeHours } from "./hours";

describe("humanizeHours", () => {
  it("returns nothing without a spec", () => {
    expect(humanizeHours(null)).toEqual([]);
  });

  it("handles 24/7", () => {
    expect(humanizeHours("24/7")).toEqual([{ days: "Todos los días", hours: "Abierto 24 horas" }]);
  });

  it("translates day ranges and closed days", () => {
    expect(humanizeHours("Mo-Fr 08:00-20:00; Sa,Su 10:00-14:00; PH off")).toEqual([
      { days: "Lun–Vie", hours: "08:00–20:00" },
      { days: "Sáb, Dom", hours: "10:00–14:00" },
      { days: "Festivos", hours: "Cerrado" },
    ]);
  });

  it("treats rules without days as every day", () => {
    expect(humanizeHours("09:00-18:00")).toEqual([{ days: "Todos los días", hours: "09:00–18:00" }]);
  });
});
