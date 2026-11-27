// 가입 전 설문 답을 이 브라우저(sessionStorage)에만 잠깐 둔다 — 창을 닫으면 사라짐
import { api } from "./api";

const KEY = "ruka.survey";
export type Answers = Record<string, number | string | null>;

export const BOOL_KEYS = new Set([
  "high_bp", "high_chol", "chol_check", "smoker", "stroke", "heart_disease", "phys_activity", "fruits", "veggies",
  "hvy_alcohol", "diff_walk", "diabetes_diagnosed", "any_healthcare", "no_doc_cost", "bp_managed",
]);

export function loadAnswers(): Answers {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) || "{}");
  } catch {
    return {};
  }
}

export function saveAnswers(a: Answers) {
  sessionStorage.setItem(KEY, JSON.stringify(a));
}

export function clearAnswers() {
  sessionStorage.removeItem(KEY);
}

/** 답(1/0)을 API 형식(true/false)으로 바꿔 제출 → 202 + prediction_id */
export async function submitSurvey(type: "INITIAL" | "WEEKLY", answers: Answers): Promise<number> {
  const body: Record<string, unknown> = { survey_type: type };
  for (const [k, v] of Object.entries(answers)) {
    if (v === null || v === undefined || v === "") continue;
    body[k] = BOOL_KEYS.has(k) ? Number(v) === 1 : v;
  }
  const res = await api<{ prediction_id: number }>("/surveys", { method: "POST", body });
  return res.prediction_id;
}
