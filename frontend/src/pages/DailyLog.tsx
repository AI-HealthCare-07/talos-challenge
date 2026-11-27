import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { Layout, Toast } from "../components/Layout";
import { Icon } from "../components/Icon";
import { addDays, md, todayKst, weekday } from "../format";
import type { DailyLog as Log, DietLight } from "../types";

interface Saved { auto_checkins: { title: string; is_achieved: boolean; current_streak: number }[] }

// 09 매일 기록 — 걸음·물·운동·식단 탭 몇 번으로 기록, 저장하면 관련 챌린지 자동 인증. 최근 7일 수정 가능
export default function DailyLog() {
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const t = todayKst();
  const day = params.get("date") ?? t;
  const [form, setForm] = useState<Log>({ log_date: day, steps: null, water_cups: null, exercise_min: null, diet_light: null });
  const [saved, setSaved] = useState<Saved | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    setSaved(null);
    setLoaded(false);
    api<Log>(`/daily-logs/${day}`)
      .then(setForm)
      .catch(() => setForm({ log_date: day, steps: null, water_cups: null, exercise_min: null, diet_light: null }))
      .finally(() => setLoaded(true)); // 불러오기 전 입력이 덮어써지지 않게 그때까지 입력 잠금
  }, [day]);

  const step = (k: "steps" | "water_cups" | "exercise_min", d: number, max: number) =>
    setForm((f) => ({ ...f, [k]: Math.min(max, Math.max(0, (f[k] ?? 0) + d)) }));

  const save = async () => {
    setError(null);
    try {
      const body: Record<string, unknown> = {};
      for (const k of ["steps", "water_cups", "exercise_min", "diet_light"] as const) if (form[k] !== null) body[k] = form[k];
      const r = await api<Saved>(`/daily-logs/${day}`, { method: "PUT", body });
      setSaved(r);
      setToast("기록을 저장했어요");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "저장하지 못했어요.");
    }
  };

  const days = Array.from({ length: 7 }, (_, i) => addDays(t, i - 6));
  return (
    <Layout>
      <div className="stack-sm">
        <h1 className="title">{day === t ? "오늘 기록하기" : `${md(day)} 기록 고치기`}</h1>
        <p className="muted">{md(day)} ({weekday(day)}) · 기록하면 관련 챌린지가 자동으로 인증돼요</p>
      </div>
      <div className="row wrap" style={{ gap: 8 }} role="tablist" aria-label="날짜">
        {days.map((d) => (
          <button key={d} role="tab" aria-selected={d === day} className={`btn sm ${d === day ? "" : "line"}`} style={{ minWidth: 64, flexDirection: "column", gap: 0, minHeight: 56 }}
            onClick={() => setParams(d === t ? {} : { date: d })}>
            <span className="tiny">{weekday(d)}</span>
            <b>{Number(d.slice(8))}</b>
          </button>
        ))}
      </div>

      <fieldset disabled={!loaded} className="grid-3" style={{ border: 0, padding: 0, margin: 0 }}>
        <Counter label="걸음 수" hint="걷기 챌린지 자동 인증" value={form.steps} unit="보" onMinus={() => step("steps", -500, 100000)} onPlus={() => step("steps", 500, 100000)}
          onInput={(v) => setForm({ ...form, steps: v })} max={100000} />
        <Counter label="물" hint="물 챌린지에 참여 중이면 자동 인증" value={form.water_cups} unit="잔" onMinus={() => step("water_cups", -1, 30)} onPlus={() => step("water_cups", 1, 30)} />
        <Counter label="운동 시간" hint="운동 챌린지 자동 인증 · 10분 단위" value={form.exercise_min} unit="분" onMinus={() => step("exercise_min", -10, 600)} onPlus={() => step("exercise_min", 10, 600)} />
      </fieldset>

      <section className="card stack">
        <h2 className="h3">오늘 식단은 어땠나요?</h2>
        <div className="grid-3">
          {([["GREEN", "가볍게", "채소·통곡물 위주"], ["YELLOW", "보통", "평소처럼"], ["RED", "무겁게", "튀김·단 음식 많음"]] as [DietLight, string, string][]).map(([v, l, s]) => (
            <button key={v} className={`option ${form.diet_light === v ? "on" : ""}`} style={{ flexDirection: "column", alignItems: "flex-start", justifyContent: "center", minHeight: 76 }}
              aria-pressed={form.diet_light === v} onClick={() => setForm({ ...form, diet_light: form.diet_light === v ? null : v })}>
              <b>{l}</b><span className="small muted">{s}</span>
            </button>
          ))}
        </div>
      </section>

      {error && <span className="err-text" role="alert">{error}</span>}
      <div className="row wrap">
        <button className="btn" onClick={save} disabled={!loaded}>저장하기</button>
        <button className="btn line" onClick={() => nav("/home")}>취소</button>
      </div>
      {saved && (
        <section className="card soft stack">
          <b>저장했어요</b>
          {saved.auto_checkins.length === 0 && <span className="small muted">이번 기록으로 인증된 챌린지는 없어요.</span>}
          {saved.auto_checkins.map((a) => (
            <div key={a.title} className="between">
              <span>{a.title}</span>
              <span className="chip">{a.is_achieved ? `인증 · 연속 ${a.current_streak}일째` : "아직 목표 전"}</span>
            </div>
          ))}
          <button className="btn sm" style={{ alignSelf: "flex-start" }} onClick={() => nav("/home")}>홈에서 보기</button>
        </section>
      )}
      <p className="tiny muted">최근 7일까지 고칠 수 있어요 · 고치면 연속일을 다시 계산해요</p>
      <Toast text={toast} onDone={() => setToast(null)} />
    </Layout>
  );
}

function Counter(p: { label: string; hint: string; value: number | null; unit: string; onMinus: () => void; onPlus: () => void; onInput?: (v: number | null) => void; max?: number }) {
  return (
    <section className="card stack" style={{ alignItems: "center", textAlign: "center" }}>
      <b>{p.label}</b>
      <div className="row" style={{ gap: 12 }}>
        <button className="check" onClick={p.onMinus} aria-label={`${p.label} 줄이기`}><Icon name="minus" /></button>
        {p.onInput ? (
          <input className="input" style={{ width: 120, textAlign: "center", fontSize: 22, fontWeight: 800 }} inputMode="numeric" aria-label={p.label}
            value={p.value ?? ""} placeholder="0" onChange={(e) => { const v = e.target.value.replace(/\D/g, ""); p.onInput!(v === "" ? null : Math.min(p.max ?? 1e9, Number(v))); }} />
        ) : (
          <span style={{ fontSize: 30, fontWeight: 800, minWidth: 64 }}>{p.value ?? 0}</span>
        )}
        <button className="check" onClick={p.onPlus} aria-label={`${p.label} 늘리기`}><Icon name="plus" /></button>
      </div>
      <span className="small muted">{p.unit} · {p.hint}</span>
    </section>
  );
}
