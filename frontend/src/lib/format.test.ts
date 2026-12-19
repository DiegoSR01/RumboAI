import { describe, expect, it } from "vitest";

import { directionsUrl, formatDistance, formatPercent, toggle } from "./format";

describe("format", () => {
  it("formats distances", () => {
    expect(formatDistance(3)).toBe("10 m");
    expect(formatDistance(437)).toBe("440 m");
    expect(formatDistance(1530)).toBe("1.5 km");
    expect(formatDistance(3000)).toBe("3 km");
    expect(formatDistance(10_000)).toBe("10 km");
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

  it("builds a directions link to the exact coordinates", () => {
    expect(directionsUrl(19.4326, -99.1332)).toContain("destination=19.432600%2C-99.133200");
  });
});
