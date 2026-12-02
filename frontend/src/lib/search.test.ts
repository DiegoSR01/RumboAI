import { describe, expect, it } from "vitest";

import { buildRecommendationRequest, type FilterState } from "./search";

const base: FilterState = { query: "", categories: [], radiusM: 5000, exploreCity: false, openNow: false, budget: null };
const at = { lat: 19.29, lon: -99.65 };

describe("buildRecommendationRequest", () => {
  it("omits empty values and keeps radius", () => {
    const req = buildRecommendationRequest({ ...base, query: "   " }, at);
    expect(req).toMatchObject({ lat: 19.29, lon: -99.65, query: null, categories: null, radius_m: 5000, explain: false });
  });

  it("explore city removes the radius (RN-02)", () => {
    const req = buildRecommendationRequest({ ...base, exploreCity: true, query: " café " }, at);
    expect(req.radius_m).toBeNull();
    expect(req.explore_city).toBe(true);
    expect(req.query).toBe("café");
  });

  it("passes categories and budget", () => {
    const req = buildRecommendationRequest({ ...base, categories: ["cafe"], budget: "low" }, at, 5);
    expect(req).toMatchObject({ categories: ["cafe"], budget: "low", limit: 5 });
  });
});
