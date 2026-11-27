import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { Bars, Line } from "../components/Charts";
import { Layout, Loading, Toast } from "../components/Layout";
import { DISEASE, num, short, todayKst, weekday } from "../format";
import type { Badge, Disease, ReportChallenges, ReportLogs, TrendResponse } from "../types";

const BADGES = [[7, "일주일 루틴"], [21, "3주 습관"], [66, "66일 완성"]] as const;

// 11 리포트 대시보드 — 추이(위험도·걸음·식단) / 기록(걸음·물·운동 막대) / 챌린지(달성률·배지)
export default function Report() {
  const [tab, setTab] = useState<"trend" | "logs" | "challenges">("trend");
  return (
    <Layout>
      <div className="between wrap">
        <h1 className="title">리포트</h1>
        <div className="seg" role="tablist">
          {([["trend", "추이"], ["logs", "기록"], ["challenges", "챌린지"]] as const).map(([k, l]) => (
            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>
          ))}
        </div>
      </div>
      {tab === "trend" && <TrendTab />}
      {tab === "logs" && <LogsTab />}
      {tab === "challenges" && <ChallengesTab />}
    </Layout>
  );
}

function TrendTab() {
  const nav = useNavigate();
  const [period, setPeriod] = useState<"7D" | "30D" | "ALL">("ALL");
  const [trend, setTrend] = useState<TrendResponse | null>(null);
  const [summary, setSummary] = useState<string>("");
  const [week, setWeek] = useState<ReportLogs | null>(null);
  const [focus, setFocus] = useState<Disease>("DIABETES");
  const [editGoal, setEditGoal] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const load = () =>
    Promise.all([
      api<TrendResponse>("/predictions/trend", { query: { period } }).then(setTrend),
      api<{ message: string }>("/reports/summary").then((s) => setSummary(s.message)),
      api<ReportLogs>("/reports/logs", { query: { period: "WEEK" } }).then(setWeek),
    ]).catch(() => setToast("불러오지 못했어요"));

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period]);

  const setGoal = async (level: "LOW" | "MEDIUM") => {
    try {
      await api(`/users/me/goals/${focus}`, { method: "PUT", body: { target_level: level } });
      setEditGoal(false);
      setToast("목표를 바꿨어요");
      load();
    } catch (e) {
      setToast(e instanceof ApiError ? e.message : "바꾸지 못했어요");
    }
  };

  if (!trend || !week) return <Loading />;
  const pts = trend.points;
  const goal = trend.goals.find((g) => g.disease === focus);
  const latest = pts[pts.length - 1];
  const latestRisk = latest ? (focus === "DIABETES" ? latest.diabetes_risk : latest.hypertension_risk) : null;
  const reached = goal && latestRisk !== null && latestRisk < goal.target_risk_max;
  const t = todayKst();
  const past = week.series.filter((s) => s.date < t && s.steps > 0);
  const diet = week.diet_ratio;
  const dietDays = week.series.length;

  return (
    <>
      <section className="card stack">
        <div className="between wrap">
          <div className="stack-sm">
            <h2 className="h2">위험도 변화 추이</h2>
            <b style={{ color: "var(--primary)" }}>{summary}</b>
          </div>
          <div className="seg">
            {([["7D", "최근 7일"], ["30D", "최근 30일"], ["ALL", "전체"]] as const).map(([k, l]) => (
              <button key={k} className={period === k ? "on" : ""} onClick={() => setPeriod(k)}>{l}</button>
            ))}
          </div>
        </div>
        <div className="row wrap" style={{ gap: 8 }}>
          {(["DIABETES", "HYPERTENSION"] as Disease[]).map((d) => {
            const vals = pts.map((p) => (d === "DIABETES" ? p.diabetes_risk : p.hypertension_risk)).filter((v): v is number => v !== null);
            return (
              <button key={d} className={`chip ${focus === d ? "solid" : "line"}`} style={{ border: 0, cursor: "pointer", padding: "8px 14px" }} onClick={() => setFocus(d)}>
                {DISEASE[d]} {vals.length ? `${Math.round(vals[0])}% → ${Math.round(vals[vals.length - 1])}%` : "진단됨"}
              </button>
            );
          })}
          {goal && (
            <span className="chip line">
              목표: {DISEASE[focus]} {goal.target_level === "LOW" ? "낮음(30% 미만)" : "보통(60% 미만)"} · {reached ? "달성" : "진행 중"} ·{" "}
              <button className="link-btn tiny" onClick={() => setEditGoal(!editGoal)}>바꾸기</button>
            </span>
          )}
        </div>
        {editGoal && (
          <div className="row wrap card soft" style={{ padding: 16 }}>
            <span className="small">{DISEASE[focus]} 목표 단계</span>
            <button className="btn sm" onClick={() => setGoal("LOW")}>낮음 (30% 미만)</button>
            <button className="btn sm ghost" onClick={() => setGoal("MEDIUM")}>보통 (60% 미만)</button>
          </div>
        )}
        {pts.length === 0 ? (
          <p className="notice">아직 예측 결과가 없어요.</p>
        ) : (
          <div style={{ cursor: "pointer" }} onClick={() => latest && nav(`/result/${latest.prediction_id}`)}>
            <Line
              labels={pts.map((p, i) => `${short(p.date)} ${i === 0 ? "첫 설문" : "재설문"}`)}
              series={[
                { name: "당뇨", values: pts.map((p) => p.diabetes_risk), color: focus === "DIABETES" ? "#5652C8" : "#C9C6EE" },
                { name: "고혈압", values: pts.map((p) => p.hypertension_risk), color: focus === "HYPERTENSION" ? "#5652C8" : "#C9C6EE" },
              ]}
              goal={goal?.target_risk_max}
            />
          </div>
        )}
        <p className="tiny muted">점 하나 = 첫 설문 또는 월요일 재설문 1회의 예측 결과 · 그래프를 누르면 최신 결과로 가요</p>
      </section>

      <div className="grid-2">
        <section className="card stack">
          <div className="between">
            <h2 className="h3">이번 주 걸음 수</h2>
            <span className="small muted">하루 평균 <b style={{ color: "var(--ink)" }}>{num(Math.round(week.averages.steps))}보</b></span>
          </div>
          <Bars data={week.series.map((s) => ({ label: weekday(s.date), value: s.steps, dim: s.date === t }))} target={7000} unit="보" />
          <span className="tiny muted">점선 = 7,000보 · 평균은 아직 끝나지 않은 오늘을 빼고 계산 ({past.length}일)</span>
        </section>
        <section className="card stack">
          <h2 className="h3">식단 · 이번 주</h2>
          {([["GREEN", "가볍게"], ["YELLOW", "보통"], ["RED", "무겁게"]] as const).map(([k, l]) => (
            <div key={k} className="stack-sm">
              <div className="between small"><span>{l}</span><b>{Math.round((diet[k] / 100) * dietDays) || 0}일 · {diet[k]}%</b></div>
              <div className="bar"><span style={{ width: `${diet[k]}%`, opacity: k === "GREEN" ? 1 : k === "YELLOW" ? 0.6 : 0.3 }} /></div>
            </div>
          ))}
        </section>
      </div>
      <Toast text={toast} onDone={() => setToast(null)} />
    </>
  );
}

function LogsTab() {
  const [period, setPeriod] = useState<"WEEK" | "30D">("WEEK");
  const [data, setData] = useState<ReportLogs | null>(null);
  useEffect(() => {
    setData(null);
    api<ReportLogs>("/reports/logs", { query: { period } }).then(setData).catch(() => undefined);
  }, [period]);
  if (!data) return <Loading />;
  const label = (d: string) => (period === "WEEK" ? weekday(d) : Number(d.slice(8)) % 5 === 0 ? short(d) : "");
  return (
    <>
      <div className="seg" style={{ alignSelf: "flex-start" }}>
        <button className={period === "WEEK" ? "on" : ""} onClick={() => setPeriod("WEEK")}>이번 주</button>
        <button className={period === "30D" ? "on" : ""} onClick={() => setPeriod("30D")}>최근 30일</button>
      </div>
      <div className="grid-2">
        {([["steps", "걸음 수", "보", 7000], ["water_cups", "물", "잔", 8], ["exercise_min", "운동 시간", "분", 30]] as const).map(([k, l, u, target]) => (
          <section key={k} className="card stack">
            <div className="between">
              <h2 className="h3">{l}</h2>
              <span className="small muted">평균 <b style={{ color: "var(--ink)" }}>{num(data.averages[k])}{u}</b></span>
            </div>
            <Bars data={data.series.map((s) => ({ label: label(s.date), value: s[k] }))} target={target} unit={u} height={150} />
          </section>
        ))}
      </div>
    </>
  );
}

function ChallengesTab() {
  const [data, setData] = useState<ReportChallenges | null>(null);
  const [badges, setBadges] = useState<Badge[]>([]);
  useEffect(() => {
    api<ReportChallenges>("/reports/challenges", { query: { period: "ALL" } }).then(setData).catch(() => undefined);
    api<{ items: Badge[] }>("/users/me/badges").then((r) => setBadges(r.items)).catch(() => undefined);
  }, []);
  if (!data) return <Loading />;
  const req = data.items.reduce((a, s) => a + s.required, 0);
  const ach = data.items.reduce((a, s) => a + s.achieved, 0);
  return (
    <div className="grid-2" style={{ alignItems: "start" }}>
      <section className="card stack">
        <h2 className="h3">가입 후 전체 달성률 (어제까지)</h2>
        <div className="row" style={{ alignItems: "baseline", gap: 12 }}>
          <span className="big">{Math.round(data.overall_rate)}%</span>
          <span className="small muted">해야 할 {req}번 중 {ach}번</span>
        </div>
        {data.items.map((s) => (
          <div key={s.user_challenge_id} className="stack-sm">
            <div className="between small">
              <b>{s.title}</b>
              <span className="muted">{s.achieved}/{s.required}{s.streak_unit === "DAY" ? "일" : "회"} · {Math.round(s.rate)}%</span>
            </div>
            <div className="bar"><span style={{ width: `${s.rate}%` }} /></div>
          </div>
        ))}
      </section>
      <section className="card stack">
        <h2 className="h3">획득 배지</h2>
        <div className="grid-3" style={{ gridTemplateColumns: "repeat(3, 1fr)" }}>
          {BADGES.map(([d, name]) => {
            const got = badges.find((b) => b.streak_days === d);
            return (
              <div key={d} className="stack-sm" style={{ alignItems: "center", textAlign: "center", opacity: got ? 1 : 0.4 }}>
                <span className="avatar" style={{ width: 64, height: 64, fontSize: 22, background: got ? "var(--primary)" : undefined, color: got ? "#fff" : undefined }}>{d}</span>
                <b className="small">{name}</b>
                <span className="tiny muted">{got ? got.challenge_title : "연속 " + d + "일"}</span>
              </div>
            );
          })}
        </div>
        <span className="tiny muted">매일 챌린지를 7·21·66일 이어서 하면 받아요</span>
      </section>
    </div>
  );
}
