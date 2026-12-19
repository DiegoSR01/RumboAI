/**
 * Alias legibles sobre los tipos generados desde el OpenAPI del backend.
 * Nunca declarar a mano un tipo del contrato: regenerar con `npm run gen:api`.
 */
import type { components } from "./schema";

type Schemas = components["schemas"];

export type RecommendationRequest = Schemas["RecommendationRequest"];
export type RecommendationResponse = Schemas["RecommendationResponse"];
export type RecommendationItem = Schemas["RecommendationItem"];
export type ScoreOut = Schemas["ScoreOut"];
export type ExplanationOut = Schemas["ExplanationOut"];
export type ExplanationRequest = Schemas["ExplanationRequest"];
export type ExplanationResponse = Schemas["ExplanationResponse"];
export type PlaceSummary = Schemas["PlaceSummary"];
export type PlaceDetail = Schemas["PlaceDetail"];
export type TagOut = Schemas["TagOut"];
export type Catalog = Schemas["Catalog"];
export type CatalogOption = Schemas["Option"];
export type Preferences = Schemas["Preferences-Input"];
export type PreferencesOut = Schemas["Preferences-Output"];
export type ProfileOut = Schemas["ProfileOut"];
export type InteractionIn = Schemas["InteractionIn"];
export type InteractionOut = Schemas["InteractionOut"];
export type CollectionOut = Schemas["CollectionOut"];
export type GeoPlace = Schemas["GeoPlace"];
export type EnsureAreaResponse = Schemas["EnsureAreaResponse"];
export type RecommendationMeta = Schemas["RecommendationMeta"];
export type Category = NonNullable<RecommendationRequest["categories"]>[number];
export type Budget = NonNullable<RecommendationRequest["budget"]>;

export interface LatLon {
  lat: number;
  lon: number;
}
