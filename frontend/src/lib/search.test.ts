import { describe, expect, it } from "vitest";

import { buildRecommendationRequest } from "./search";

const base = { query: "  ", categories: [], radiusM: 3000, openNow: false, budget: null };

describe("buildRecommendationRequest", () => {
  it("omits empty fields", () => {
    const req = buildRecommendationRequest(base, { lat: 1, lon: 2 });
    expect(req).toMatchObject({ lat: 1, lon: 2, query: null, categories: null, radius_m: 3000, preferences: null });
  });

  it("sends intent, categories and guest preferences", () => {
    const req = buildRecommendationRequest(
      { ...base, query: " tacos baratos ", categories: ["restaurant"], openNow: true },
      { lat: 1, lon: 2 },
      { categories: ["cafe"] },
    );
    expect(req.query).toBe("tacos baratos");
    expect(req.categories).toEqual(["restaurant"]);
    expect(req.open_now).toBe(true);
    expect(req.preferences).toEqual({ categories: ["cafe"] });
  });
});
