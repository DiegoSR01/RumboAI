import { describe, expect, it } from "vitest";

import { categoryIcon, formatDistance, formatPercent, toggle } from "./format";

describe("format", () => {
  it("formats distances", () => {
    expect(formatDistance(3)).toBe("10 m");
    expect(formatDistance(437)).toBe("440 m");
    expect(formatDistance(1530)).toBe("1.5 km");
  });

  it("formats percentages and nulls", () => {
    expect(formatPercent(0.834)).toBe("83%");
    expect(formatPercent(null)).toBe("—");
  });

  it("toggles list membership immutably", () => {
    const base = ["a"];
    expect(toggle(base, "b")).toEqual(["a", "b"]);
    expect(toggle(base, "a")).toEqual([]);
    expect(base).toEqual(["a"]);
  });

  it("falls back to a generic icon", () => {
    expect(categoryIcon("cafe")).toBe("☕");
    expect(categoryIcon("unknown")).toBe("📍");
  });
});
