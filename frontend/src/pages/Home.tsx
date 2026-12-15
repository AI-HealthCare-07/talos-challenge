import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { Layout, Loading, Toast } from "../components/Layout";
import { Icon } from "../components/Icon";
import { addDays, DISEASE, LEVEL, md, num, todayKst, weekday } from "../format";
import type { DailyLog, Prediction, TodayCard, TodayReco, TodayResponse, TrendResponse } from "../types";

// 08 홈 · 오늘의 카드 — 오늘 달성률, 위험도 카드, 오늘의 챌린지(체크 원 탭), 기록 달력, AI 오늘의 예방 행동
export default function Home() {
  const { user } = useAuth();
  const [today, setToday] = useState<TodayResponse | null>(null);
  const [pred, setPred] = useState<Prediction | null | undefined>(undefined);
  const [summary, setSummary] = useState<string | null>(null);
  const [goals, setGoals] = useState<TrendResponse["goals"]>([]);
  const [logs, setLogs] = useState<DailyLog[]>([]);
  const [toast, setToast] = useState<string | null>(null);
  const t = todayKst();

  const load = useCallback(async () => {
    const monthStart = t.slice(0, 8) + "01";
    const [td, p, s, g, l] = await Promise.all([
      api<TodayResponse>("/user-challenges/today"),
      api<Prediction>("/predictions/latest").catch(() => null),
      api<{ message: string }>("/reports/summary").catch(() => null),
      api<{ items: TrendResponse["goals"] }>("/users/me/goals").catch(() => ({ items: [] })),
      api<{ items: DailyLog[] }>("/daily-logs", { query: { start_date: addDays(t, -40) < monthStart ? addDays(t, -40) : monthStart, end_date: t } }).catch(() => ({ items: [] })),
    ]);
    setToday(td);
    setPred(p);
    setSummary(s?.message ?? null);
    setGoals(g.items);
    setLogs(l.items);
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const toggle = async (c: TodayCard) => {
    try {
      if (c.is_achieved) {
        await api(`/user-challenges/${c.user_challenge_id}/checkins/${t}`, { method: "DELETE" });
        setToast("인증을 취소했어요");
      } else {
        const r = await api<{ current_streak: number; new_badge: { name: string } | null }>(`/user-challenges/${c.user_challenge_id}/checkins/${t}`, { method: "PUT", body: {} });
        setToast(r.new_badge ? `배지 획득: ${r.new_badge.name}!` : `인증 완료 · ${r.current_streak}일 연속`);
      }
      await load();
    } catch (e) {
      setToast(e instanceof ApiError ? e.message : "처리하지 못했어요");
    }
  };

  if (!today || pred === undefined) return <Layout><Loading /></Layout>;

  const done = today.cards.filter((c) => c.is_achieved).length;
  const focus = pred?.results.find((r) => r.disease === "DIABETES" && r.level !== "DIAGNOSED") ?? pred?.results.find((r) => r.level !== "DIAGNOSED");
  const goal = focus && goals.find((g) => g.disease === focus.disease);
  const reached = focus && goal && focus.risk !== null && focus.risk < goal.target_risk_max;
  const nextHint = today.cards.find((c) => !c.is_achieved && c.goal_type === "NUMBER" && c.target_value);
  const logged = new Set(logs.map((l) => l.log_date));
  let streak = 0;
  for (let d = logged.has(t) ? t : addDays(t, -1); logged.has(d); d = addDays(d, -1)) streak++;

  return (
    <Layout>
      <div className="between wrap">
        <div className="stack-sm">
          <span className="small muted">{md(t)} {weekday(t)}요일</span>
          <h1 className="title">안녕하세요, {user?.nickname}님</h1>
        </div>
        <Link to="/log" className="btn sm ghost"><Icon name="plus" size={18} /> 오늘 기록하기</Link>
      </div>

      <div className="grid-2">
        <section className="card primary stack" aria-label="오늘 달성률">
          <span className="small muted">오늘</span>
          <div className="row" style={{ alignItems: "baseline", gap: 10 }}>
            <span className="big">{Math.round(today.achievement_rate)}%</span>
          </div>
          <b style={{ fontSize: 17 }}>
            {today.cards.length === 0 ? "참여 중인 챌린지가 없어요" : `오늘 챌린지 ${today.cards.length}개 중 ${done}개를 끝냈어요`}
          </b>
          <div className="bar" style={{ background: "rgba(255,255,255,.25)" }}><span style={{ width: `${today.achievement_rate}%`, background: "#fff" }} /></div>
          {nextHint && (
            <span className="small muted">
              {nextHint.title.includes("걷기") ? "걷기" : nextHint.title} {num((nextHint.target_value ?? 0) - (nextHint.value ?? 0))}{nextHint.unit ?? ""}만 더 하면 오늘 완료!
            </span>
          )}
          {today.all_done && <span className="small muted">오늘 챌린지를 모두 끝냈어요 👏</span>}
        </section>

        {focus ? (
          <Link to={`/result/${pred!.id}`} className="card stack" style={{ color: "var(--ink)" }}>
            <span className="small muted">{DISEASE[focus.disease]} 위험도 · {pred?.completed_at ? md(pred.completed_at) : ""} 설문</span>
            <div className="row" style={{ alignItems: "baseline", gap: 10 }}>
              <span className="big">{Math.round(focus.risk ?? 0)}<span style={{ fontSize: 22 }}>%</span></span>
              <span className="chip">{LEVEL[focus.level]}{reached ? " · 목표 달성" : ""}</span>
            </div>
            {summary && <b style={{ fontSize: 15 }}>{summary}</b>}
            <span className="small" style={{ color: "var(--primary)", fontWeight: 700 }}>내 결과·위험 요인 보기 <Icon name="chev" size={14} /></span>
          </Link>
        ) : (
          <div className="card soft stack">
            <b>{pred ? "진단받은 질환은 관리 챌린지를 보여드려요" : "아직 설문 결과가 없어요"}</b>
            {!pred && <Link to="/concern" className="btn sm" style={{ alignSelf: "flex-start" }}>설문하기</Link>}
          </div>
        )}
      </div>

      <section className="stack">
        <div className="between">
          <h2 className="h2">오늘의 챌린지</h2>
          <Link to="/challenges" className="small" style={{ fontWeight: 700 }}>전체 보기</Link>
        </div>
        {today.cards.length === 0 && (
          <div className="card soft stack">
            <b>첫 기록을 남겨 보세요</b>
            <span className="small muted">챌린지에 참여하면 기록할 때 자동으로 인증돼요.</span>
            <Link to="/challenges" className="btn sm" style={{ alignSelf: "flex-start" }}>챌린지 고르기</Link>
          </div>
        )}
        <div className="stack">
          {today.cards.map((c) => (
            <div key={c.user_challenge_id} className="card row" style={{ gap: 16, padding: "18px 20px" }}>
              {c.goal_type === "CHECK" ? (
                <button className={`check ${c.is_achieved ? "on" : ""}`} onClick={() => toggle(c)} aria-label={c.is_achieved ? `${c.title} 인증 취소` : `${c.title} 인증`}>
                  {c.is_achieved && <Icon name="check" color="#fff" width={2.4} />}
                </button>
              ) : (
                <Link to="/log" className={`check ${c.is_achieved ? "on" : ""}`} aria-label={`${c.title} 기록하기`}>
                  {c.is_achieved ? <Icon name="check" color="#fff" width={2.4} /> : <Icon name="plus" size={18} color="#5652C8" />}
                </Link>
              )}
              <div className="stack-sm" style={{ flex: 1, minWidth: 0 }}>
                <div className="between">
                  <b>{c.title}</b>
                  <span className="chip line"><Icon name="fire" size={14} /> {c.current_streak}{c.streak_unit === "DAY" ? "일" : "주"} 연속</span>
                </div>
                {c.goal_type === "NUMBER" ? (
                  <>
                    <div className="bar"><span style={{ width: `${c.progress}%` }} /></div>
                    <span className="small muted">{num(c.value ?? 0)} / {num(c.target_value)}{c.unit} · 기록하면 자동 인증</span>
                  </>
                ) : (
                  <span className="small muted">{c.is_achieved ? "오늘 완료" : "탭 한 번으로 인증"}</span>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <Calendar today={t} logged={logged} streak={streak} />
        <AiReco onToast={setToast} />
      </div>
      <Toast text={toast} onDone={() => setToast(null)} />
    </Layout>
  );
}

function Calendar({ today, logged, streak }: { today: string; logged: Set<string>; streak: number }) {
  const first = today.slice(0, 8) + "01";
  const startPad = (new Date(first + "T00:00:00Z").getUTCDay() + 6) % 7; // 월요일 시작
  const days: string[] = [];
  for (let d = first; d.slice(0, 7) === first.slice(0, 7); d = addDays(d, 1)) days.push(d);
  return (
    <section className="card stack">
      <h2 className="h3">{Number(today.slice(0, 4))}년 {Number(today.slice(5, 7))}월</h2>
      <div className="cal">
        {["월", "화", "수", "목", "금", "토", "일"].map((w) => <span key={w}>{w}</span>)}
        {Array.from({ length: startPad }).map((_, i) => <b key={`p${i}`} className="off" />)}
        {days.map((d) => (
          <b key={d} className={`${logged.has(d) ? "done" : ""} ${d === today ? "today" : ""} ${d > today ? "off" : ""}`}>{Number(d.slice(8))}</b>
        ))}
      </div>
      <span className="small muted">{streak > 0 ? `${streak}일 연속으로 기록했어요` : "오늘 첫 기록을 남겨 보세요"}</span>
    </section>
  );
}

function AiReco({ onToast }: { onToast: (t: string) => void }) {
  const [reco, setReco] = useState<TodayReco | null>(null);
  useEffect(() => {
    let alive = true;
    let tries = 0;
    const poll = async () => {
      const r = await api<TodayReco>("/recommendations/today").catch(() => null);
      if (!alive) return;
      if (r) setReco(r);
      if (r?.status === "GENERATING" && tries++ < 10) setTimeout(poll, 3000); // 워커가 만들면 바뀜
    };
    poll();
    return () => {
      alive = false;
    };
  }, []);

  const rate = async (i: number, rating: "LIKE" | "DISLIKE") => {
    if (!reco?.id) return;
    try {
      await api(`/recommendations/${reco.id}/feedback`, { method: "PUT", body: { item_index: i, rating } });
      setReco({ ...reco, my_ratings: [...reco.my_ratings.filter((m) => m.item_index !== i), { item_index: i, rating }] });
      onToast(rating === "LIKE" ? "좋아요를 남겼어요" : "이런 유형은 다음 추천에서 뺄게요");
    } catch (e) {
      onToast(e instanceof ApiError ? e.message : "저장하지 못했어요");
    }
  };

  if (!reco) return <div className="skeleton" />;
  return (
    <section className="card stack" aria-live="polite">
      <div className="between">
        <h2 className="h3">AI 오늘의 예방 행동</h2>
        {reco.status === "GENERATING" ? <span className="chip line">맞춤 추천 만드는 중</span> : reco.is_fallback ? <span className="chip line">기본 추천</span> : <span className="chip">AI 맞춤</span>}
      </div>
      {reco.items.map((it, i) => {
        const mine = reco.my_ratings.find((m) => m.item_index === i)?.rating;
        return (
          <div key={i} className="card soft stack-sm" style={{ padding: 18 }}>
            <b>{it.title}</b>
            <span className="small muted">{it.reason}</span>
            {reco.id && (
              <div className="row" style={{ gap: 8 }}>
                <button className={`chip ${mine === "LIKE" ? "solid" : "line"}`} style={{ border: 0, cursor: "pointer" }} aria-pressed={mine === "LIKE"} onClick={() => rate(i, "LIKE")}><Icon name="thumb" size={14} /> 좋아요</button>
                <button className={`chip ${mine === "DISLIKE" ? "solid" : "line"}`} style={{ border: 0, cursor: "pointer" }} aria-pressed={mine === "DISLIKE"} onClick={() => rate(i, "DISLIKE")}><Icon name="thumbDown" size={14} /> 별로예요</button>
              </div>
            )}
          </div>
        );
      })}
      <p className="tiny muted">최근 7일 기록과 위험 요인으로 하루 한 번 만들어요 · 별로예요를 누른 유형은 다음 추천에서 빼요 · 진단이나 약 복용 조언은 하지 않아요</p>
    </section>
  );
}
