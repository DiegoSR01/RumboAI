/**
 * Cliente HTTP tipado del backend. Un único punto para URL base, token, timeouts
 * y traducción del formato de error `{"error": {"code", "message"}}`.
 */
import type {
  Catalog,
  EnsureAreaResponse,
  GeoPlace,
  CollectionOut,
  ExplanationRequest,
  ExplanationResponse,
  InteractionIn,
  InteractionOut,
  PlaceDetail,
  Preferences,
  ProfileOut,
  RecommendationRequest,
  RecommendationResponse,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly retryAfter?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export type TokenProvider = () => Promise<string | null>;

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
}

export async function parseError(res: Response): Promise<ApiError> {
  let code = "http_error";
  let message = `Error ${res.status}`;
  try {
    const data = (await res.json()) as { error?: { code?: string; message?: string } };
    code = data.error?.code ?? code;
    message = data.error?.message ?? message;
  } catch {
    /* cuerpo no JSON */
  }
  const retry = Number(res.headers.get("Retry-After"));
  return new ApiError(res.status, code, message, Number.isFinite(retry) && retry > 0 ? retry : undefined);
}

export function createApiClient(getToken: TokenProvider, baseUrl: string = API_URL) {
  async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
    const token = await getToken();
    const timeout = AbortSignal.timeout(opts.timeoutMs ?? 70_000); // Render free despierta en ~50 s
    const signal = opts.signal ? AbortSignal.any([opts.signal, timeout]) : timeout;
    const res = await fetch(`${baseUrl}${path}`, {
      method: opts.method ?? "GET",
      headers: {
        ...(opts.body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal,
    });
    if (!res.ok) throw await parseError(res);
    return (res.status === 204 ? undefined : await res.json()) as T;
  }

  return {
    catalog: () => request<Catalog>("/v1/catalog"),
    recommend: (body: RecommendationRequest, signal?: AbortSignal) =>
      request<RecommendationResponse>("/v1/recommendations", { method: "POST", body, signal }),
    explain: (body: ExplanationRequest, signal?: AbortSignal) =>
      request<ExplanationResponse>("/v1/recommendations/explanations", {
        method: "POST",
        body,
        signal,
        timeoutMs: 8_000,
      }),
    place: (id: string) => request<PlaceDetail>(`/v1/places/${id}`),
    geoSearch: (q: string, near?: { lat: number; lon: number }, signal?: AbortSignal) => {
      const params = new URLSearchParams({ q });
      if (near) {
        params.set("lat", near.lat.toFixed(3));
        params.set("lon", near.lon.toFixed(3));
      }
      return request<GeoPlace[]>(`/v1/geo/search?${params}`, { signal, timeoutMs: 8_000 });
    },
    geoReverse: (lat: number, lon: number) =>
      request<GeoPlace>(`/v1/geo/reverse?lat=${lat.toFixed(5)}&lon=${lon.toFixed(5)}`, { timeoutMs: 8_000 }),
    ensureArea: (lat: number, lon: number, radiusM: number, signal?: AbortSignal) =>
      request<EnsureAreaResponse>("/v1/areas/ensure", {
        method: "POST",
        body: { lat, lon, radius_m: radiusM },
        signal,
        timeoutMs: 90_000,
      }),
    profile: () => request<ProfileOut>("/v1/me/profile"),
    saveProfile: (prefs: Preferences) =>
      request<ProfileOut>("/v1/me/profile", { method: "PUT", body: prefs }),
    interact: (body: InteractionIn) =>
      request<InteractionOut>("/v1/me/interactions", { method: "POST", body }),
    collections: () => request<CollectionOut[]>("/v1/me/collections"),
    createCollection: (name: string) =>
      request<CollectionOut>("/v1/me/collections", { method: "POST", body: { name } }),
    deleteCollection: (id: string) =>
      request<void>(`/v1/me/collections/${id}`, { method: "DELETE" }),
    addToCollection: (id: string, placeId: string) =>
      request<void>(`/v1/me/collections/${id}/places`, { method: "POST", body: { place_id: placeId } }),
    removeFromCollection: (id: string, placeId: string) =>
      request<void>(`/v1/me/collections/${id}/places/${placeId}`, { method: "DELETE" }),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
