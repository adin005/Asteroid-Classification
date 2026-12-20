export interface Feature {
  name: string;
  label: string;
  required: boolean;
  leaky?: boolean;
  min?: number;
  max?: number;
}

/** The 9 features used by the base paper (arXiv:2504.18605). */
export const FEATURES: Feature[] = [
  { name: 'e', label: 'Eccentricity (e)', required: true, min: 0, max: 0.9999 },
  { name: 'a', label: 'Semi-major axis (a, AU)', required: true, min: 0 },
  { name: 'q', label: 'Perihelion distance (q, AU)', required: true, min: 0 },
  { name: 'i', label: 'Inclination (i, deg)', required: true, min: 0, max: 180 },
  { name: 'tp', label: 'Time of perihelion (tp, JD)', required: true },
  { name: 'H', label: 'Absolute magnitude (H)', required: true, leaky: true },
  { name: 'diameter', label: 'Diameter (km, optional)', required: false, min: 0 },
  { name: 'albedo', label: 'Albedo (0–1, optional)', required: false, min: 0, max: 1 },
  { name: 'moid', label: 'Earth MOID (AU)', required: true, leaky: true, min: 0 },
];

/** Catalogue PHA 1620 Geographos-like example (hazardous). */
export const EXAMPLE_HAZARDOUS: Record<string, number> = {
  e: 0.8270213269059251, a: 1.078168924000127, q: 0.1865002298448085, i: 22.82211332714178,
  tp: 2459191.2305841125, H: 16.9, diameter: 1.0, albedo: 0.51, moid: 0.0342447,
};
