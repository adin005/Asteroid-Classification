export interface User {
  id: number;
  name: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  token: string;
}

export type LabelStatus = 'FRAGILE' | 'STABLE-PHA' | 'STABLE-NON-PHA';

export interface Asteroid {
  id: number;
  spk_ref: string;
  name: string;
  neo: boolean;
  pha: boolean;
  orbit_class: string | null;
  p_pha: number | null;
  label_status: LabelStatus;
  elements: Record<string, number | null>;
}

export interface Page<T> {
  data: T[];
  page: number;
  limit: number;
  total: number;
}

export type Decision = 'HAZARDOUS' | 'SAFE' | 'FOLLOW-UP';
export type Mode = 'full' | 'leakage_free';

export interface Prediction {
  id: number;
  asteroid_id: number | null;
  mode: Mode;
  input: Record<string, number | string | null>;
  decision: Decision;
  hazardous_score: number;
  prediction_set: string[];
  model_version: string;
  created_at: string;
  guarantee?: string | null;
  disclaimer?: string | null;
}

export interface Stability {
  p_pha: number;
  label_status: LabelStatus;
  moid_used_au: number;
  moid_p05_au: number;
  moid_p95_au: number;
  p_moid_le_limit: number;
  p_h_le_limit: number;
  samples: number;
  sigma_H_assumed: number;
}

export interface Health {
  status: string;
  version: string;
  database: string;
  catalog_size: number;
  ml_service: string;
}
