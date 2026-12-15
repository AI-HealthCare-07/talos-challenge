// 백엔드 응답 타입 (FastAPI OpenAPI 스키마와 같은 이름)
export type Disease = "DIABETES" | "HYPERTENSION";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH" | "DIAGNOSED";
export type Concern = "DIABETES" | "HYPERTENSION" | "BOTH" | "UNKNOWN";
export type DietLight = "GREEN" | "YELLOW" | "RED";
export type Category = "WALK" | "WATER" | "EXERCISE" | "DIET" | "SLEEP" | "QUIT";

export interface User {
  id: number;
  email: string;
  nickname: string;
  height_cm: number | null;
  is_admin: boolean;
  agree_model_training: boolean;
  created_at: string;
}

export interface Question {
  key: string;
  label: string;
  input: "SINGLE" | "NUMBER" | "SCALE";
  required: boolean;
  options: { value: number | string; label: string }[] | null;
  min: number | null;
  max: number | null;
  why: string;
  show_if: { key: string; value: number | string } | null;
}

export interface TopFactor {
  feature: string;
  label: string;
  contribution_pct: number;
}

export interface DiseaseResult {
  disease: Disease;
  risk: number | null;
  level: RiskLevel;
  model_version: string;
  top_factors: TopFactor[];
}

export interface Prediction {
  id: number;
  survey_id: number;
  status: "PENDING" | "PROCESSING" | "DONE" | "FAILED";
  results: DiseaseResult[];
  lifestyle_type: string | null;
  error_detail: string | null;
  disclaimer: string;
  completed_at: string | null;
}

export interface Projection {
  weeks: number;
  assumptions: string[];
  results: { disease: Disease; now: number; expected: number }[];
}

export interface ChallengeItem {
  id: number;
  title: string;
  category: Category;
  description: string | null;
  goal_type: "CHECK" | "NUMBER";
  target_value: number | null;
  unit: string | null;
  frequency_per_week: number;
  joined: boolean;
}

export interface UserChallenge {
  id: number;
  challenge: ChallengeItem;
  status: "ACTIVE" | "QUIT" | "COMPLETED";
  current_streak: number;
  best_streak: number;
  streak_unit: "DAY" | "WEEK";
  started_at: string;
}

export interface TodayCard {
  user_challenge_id: number;
  title: string;
  goal_type: "CHECK" | "NUMBER";
  target_value: number | null;
  unit: string | null;
  value: number | null;
  is_achieved: boolean;
  progress: number;
  current_streak: number;
  streak_unit: "DAY" | "WEEK";
}

export interface TodayResponse {
  date: string;
  achievement_rate: number;
  all_done: boolean;
  cards: TodayCard[];
}

export interface DailyLog {
  log_date: string;
  steps: number | null;
  water_cups: number | null;
  exercise_min: number | null;
  diet_light: DietLight | null;
  editable?: boolean;
}

export interface ChallengeStat {
  user_challenge_id: number;
  title: string;
  achieved: number;
  required: number;
  rate: number;
  current_streak: number;
  best_streak: number;
  streak_unit: "DAY" | "WEEK";
}

export interface ReportChallenges {
  overall_rate: number;
  items: ChallengeStat[];
  badges_count: number;
}

export interface ReportLogs {
  period: string;
  series: { date: string; steps: number; water_cups: number; exercise_min: number }[];
  averages: { steps: number; water_cups: number; exercise_min: number };
  diet_ratio: Record<DietLight, number>;
}

export interface TrendResponse {
  period: string;
  points: { prediction_id: number; date: string; diabetes_risk: number | null; hypertension_risk: number | null }[];
  goals: { disease: Disease; target_level: "LOW" | "MEDIUM"; target_risk_max: number }[];
}

export interface RecoItem {
  title: string;
  reason: string;
  action_type: string;
}

export interface TodayReco {
  id: number | null;
  rec_date: string;
  status: "READY" | "GENERATING";
  items: RecoItem[];
  is_fallback: boolean;
  my_ratings: { item_index: number; rating: "LIKE" | "DISLIKE" }[];
}

export interface Badge {
  code: string;
  name: string;
  streak_days: number;
  challenge_title: string;
  earned_at: string;
}

export interface ModelVersion {
  id: number;
  disease: Disease;
  version: string;
  algorithm: string;
  status: "TRAINING" | "READY" | "ACTIVE" | "RETIRED" | "FAILED";
  auc: number | null;
  f1: number | null;
  recall: number | null;
  train_rows: number | null;
  feedback_rows: number | null;
  trained_at: string | null;
  error_message: string | null;
}
