import type { Disease, RiskLevel } from "./types";

export const DISEASE: Record<Disease, string> = { DIABETES: "당뇨", HYPERTENSION: "고혈압" };
export const LEVEL: Record<RiskLevel, string> = { LOW: "낮음", MEDIUM: "보통", HIGH: "높음", DIAGNOSED: "진단됨" };
export const CATEGORY: Record<string, string> = {
  WALK: "걷기", WATER: "수분", EXERCISE: "운동", DIET: "식단", SLEEP: "수면", QUIT: "금연·절주",
};
const WEEKDAY = ["일", "월", "화", "수", "목", "금", "토"];

/** 한국 시간 기준 YYYY-MM-DD */
export function todayKst(): string {
  return new Date(Date.now() + 9 * 3600_000).toISOString().slice(0, 10);
}

export function addDays(iso: string, n: number): string {
  const d = new Date(iso + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export function weekday(iso: string): string {
  return WEEKDAY[new Date(iso + "T00:00:00Z").getUTCDay()];
}

export function md(iso: string): string {
  const [, m, d] = iso.slice(0, 10).split("-");
  return `${Number(m)}월 ${Number(d)}일`;
}

export function short(iso: string): string {
  const [, m, d] = iso.slice(0, 10).split("-");
  return `${Number(m)}/${Number(d)}`;
}

export const pct = (v: number | null | undefined) => (v === null || v === undefined ? "-" : `${Math.round(v)}%`);
export const num = (v: number | null | undefined) => (v === null || v === undefined ? "-" : v.toLocaleString("ko-KR"));

export function frequency(n: number): string {
  return n >= 7 ? "매일" : `주 ${n}회`;
}
