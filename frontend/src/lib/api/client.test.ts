import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, createApiClient } from "./client";

afterEach(() => vi.unstubAllGlobals());

function mockFetch(response: Response) {
  const fn = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("api client", () => {
  it("sends bearer token and JSON body", async () => {
    const fetchMock = mockFetch(new Response(JSON.stringify({ results: [], meta: {} }), { status: 200 }));
    const api = createApiClient(async () => "tok", "https://api.test");
    await api.recommend({ lat: 1, lon: 2 });
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(url).toBe("https://api.test/v1/recommendations");
    expect(init.headers.Authorization).toBe("Bearer tok");
    expect(JSON.parse(init.body)).toEqual({ lat: 1, lon: 2 });
  });

  it("omits auth header for guests", async () => {
    const fetchMock = mockFetch(new Response("{}", { status: 200 }));
    await createApiClient(async () => null, "https://api.test").catalog();
    expect(fetchMock.mock.calls[0]![1].headers.Authorization).toBeUndefined();
  });

  it("maps backend errors to ApiError", async () => {
    mockFetch(
      new Response(JSON.stringify({ error: { code: "rate_limited", message: "Espera" } }), {
        status: 429,
        headers: { "Retry-After": "12" },
      }),
    );
    const err = await createApiClient(async () => null, "https://api.test").catalog().catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 429, code: "rate_limited", message: "Espera", retryAfter: 12 });
  });

  it("handles 204 responses", async () => {
    mockFetch(new Response(null, { status: 204 }));
    await expect(createApiClient(async () => null, "https://api.test").deleteCollection("x")).resolves.toBeUndefined();
  });
});
