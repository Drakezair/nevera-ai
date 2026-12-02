export type Confidence = "alta" | "media" | "baja";
export type Diet = "ninguna" | "vegetariana" | "vegana" | "sin gluten" | "sin lactosa";
export type Difficulty = "fácil" | "media" | "difícil";

export interface Ingredient {
  name: string;
  quantity?: string | null;
  confidence: Confidence;
}

export interface LLMMetrics {
  model: string;
  latency_ms: number;
  tokens_per_second?: number | null;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  load_ms?: number | null;
  attempts: number;
}

export interface AnalyzeResponse {
  ingredients: Ingredient[];
  model: string;
  latency_ms: number;
  metrics: LLMMetrics;
  timings_ms: Record<string, number>;
}

export interface Preferences {
  diet: Diet;
  max_minutes: number;
  servings: number;
}

export interface RecipeIngredient {
  name: string;
  quantity?: string | null;
  have: boolean;
}

export interface Recipe {
  title: string;
  description: string;
  minutes: number;
  difficulty: Difficulty;
  servings: number;
  ingredients: RecipeIngredient[];
  uses: string[];
  missing: string[];
  steps: string[];
  have_count: number;
  total_count: number;
  corrections: string[];
}

export interface ShoppingItem {
  name: string;
  recipes: string[];
}

export interface ValidationReport {
  generated: number;
  kept: number;
  missing_fixed: number;
  discarded: { title: string; reason: string }[];
}

export interface RecipesResponse {
  recipes: Recipe[];
  shopping_list: ShoppingItem[];
  validation: ValidationReport;
  metrics: LLMMetrics;
}

export interface DemoResponse {
  ingredients: Ingredient[];
  prefs: Preferences;
  recipes: RecipesResponse;
}

export interface HealthResponse {
  status: string;
  version: string;
  llm_mode: "ollama" | "mock";
  llm: { status: "up" | "down" | "degraded"; models_present?: Record<string, boolean>; error?: string };
  models: { vision: string; text: string };
  redis: "up" | "down";
  queue: QueueState;
}

export interface QueueState {
  active: number;
  waiting: number;
  max_concurrent: number;
  max_queue: number;
}

export interface EvalRun {
  date: string;
  mode: "ollama" | "mock";
  vision_model: string;
  text_model: string;
  synthetic?: boolean;
  dataset?: string;
  image_max_side?: number;
  vision?: {
    dataset: string;
    images: number;
    errors?: number;
    vocabulary_size?: number;
    oov_per_image?: number;
    precision: number;
    recall: number;
    f1: number;
    macro_f1?: number | null;
    latency_ms: { p50: number | null; p95: number | null };
    tokens_per_second?: number | null;
    per_image: {
      image: string;
      precision?: number;
      recall?: number;
      f1?: number;
      latency_ms?: number;
      false_positives?: string[];
      false_negatives?: string[];
      error?: string;
    }[];
  };
  recipes?: {
    cases: number;
    recipes_generated: number;
    recipes_kept: number;
    missing_consistent_pct: { before: number | null; after: number | null };
    respects_prefs_pct: { before: number | null; after: number | null };
    latency_ms: { p50: number | null; p95: number | null };
    tokens_per_second?: number | null;
  };
}

export interface EvalsResponse {
  latest: EvalRun | null;
  runs: EvalRun[];
}
