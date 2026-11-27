import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { Layout, Loading, Toast } from "../components/Layout";
import { Icon } from "../components/Icon";
import { CATEGORY, frequency } from "../format";
import type { ChallengeItem, ReportChallenges, TodayResponse, UserChallenge } from "../types";

const CATS = ["", "WALK", "WATER", "EXERCISE", "DIET", "SLEEP", "QUIT"];

// 10 챌린지 — 둘러보기/참여 중, 분류 필터, 참여·그만두기, 이번 주 달성률, 연속 달성
export default function Challenges() {
  const [tab, setTab] = useState<"all" | "mine">("all");
  const [cat, setCat] = useState("");
  const [list, setList] = useState<ChallengeItem[] | null>(null);
  const [mine, setMine] = useState<UserChallenge[]>([]);
  const [week, setWeek] = useState<{ achieved: number; required: number } | null>(null);
  const [confirm, setConfirm] = useState<UserChallenge | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [l, m, r, td] = await Promise.all([
      api<{ items: ChallengeItem[] }>("/challenges", { query: { category: cat || undefined } }),
      api<{ items: UserChallenge[] }>("/user-challenges", { query: { status: "ACTIVE" } }),
      api<ReportChallenges>("/reports/challenges", { query: { period: "WEEK" } }),
      api<TodayResponse>("/user-challenges/today"),
    ]);
    setList(l.items);
    setMine(m.items);
    // 이번 주 달성률 = 어제까지 집계 + 오늘 (매일 챌린지는 오늘도 1번 해야 할 일, 주 N회는 주 단위 목표에 포함)
    let achieved = 0;
    let required = 0;
    for (const s of r.items) {
      const uc = m.items.find((x) => x.id === s.user_challenge_id);
      const card = td.cards.find((c) => c.user_challenge_id === s.user_challenge_id);
      const daily = (uc?.challenge.frequency_per_week ?? 7) >= 7;
      const req = s.required + (daily && card ? 1 : 0);
      const ach = Math.min(req, s.achieved + (card?.is_achieved ? 1 : 0));
      achieved += ach;
      required += req === 0 && !daily ? uc?.challenge.frequency_per_week ?? 0 : req;
    }
    setWeek({ achieved, required });
  }, [cat]);

  useEffect(() => {
    load().catch(() => setToast("불러오지 못했어요"));
  }, [load]);

  const join = async (c: ChallengeItem) => {
    try {
      await api("/user-challenges", { method: "POST", body: { challenge_id: c.id, source: "MANUAL" } });
      setToast(`'${c.title}' 참여를 시작했어요`);
      await load();
    } catch (e) {
      setToast(e instanceof ApiError ? (e.code === "CHALLENGE_LIMIT" ? "챌린지는 동시에 5개까지예요. 하나를 그만두면 새로 참여할 수 있어요." : e.message) : "참여하지 못했어요");
    }
  };

  const quit = async (uc: UserChallenge) => {
    try {
      await api(`/user-challenges/${uc.id}`, { method: "PATCH", body: { status: "QUIT" } });
      setConfirm(null);
      setToast("그만뒀어요. 기록은 남아요");
      await load();
    } catch (e) {
      setToast(e instanceof ApiError ? e.message : "처리하지 못했어요");
    }
  };

  if (!list) return <Layout><Loading /></Layout>;
  const shown = tab === "all" ? list : list.filter((c) => c.joined);
  const rate = week && week.required ? Math.round((week.achieved / week.required) * 100) : 0;

  return (
    <Layout>
      <div className="between wrap">
        <div className="stack-sm">
          <h1 className="title">챌린지 고르기</h1>
          <p className="muted">동시에 5개까지 할 수 있어요 · 지금 {mine.length}개 참여 중</p>
        </div>
        <div className="seg" role="tablist">
          <button role="tab" aria-selected={tab === "all"} className={tab === "all" ? "on" : ""} onClick={() => setTab("all")}>둘러보기</button>
          <button role="tab" aria-selected={tab === "mine"} className={tab === "mine" ? "on" : ""} onClick={() => setTab("mine")}>참여 중</button>
        </div>
      </div>

      <div className="grid-2" style={{ gridTemplateColumns: "minmax(0,2fr) minmax(280px,1fr)", alignItems: "start" }}>
        <div className="stack">
          {tab === "all" && (
            <div className="row wrap" style={{ gap: 8 }}>
              {CATS.map((c) => (
                <button key={c} className={`chip ${cat === c ? "solid" : "line"}`} style={{ border: 0, cursor: "pointer", padding: "8px 14px" }} onClick={() => setCat(c)} aria-pressed={cat === c}>
                  {c ? CATEGORY[c] : "전체"}
                </button>
              ))}
            </div>
          )}
          {shown.length === 0 && <div className="card soft">아직 참여 중인 챌린지가 없어요.</div>}
          {shown.map((c) => {
            const uc = mine.find((m) => m.challenge.id === c.id);
            return (
              <div key={c.id} className="card between" style={{ padding: "18px 20px", borderColor: c.joined ? "var(--primary)" : undefined }}>
                <div className="stack-sm" style={{ gap: 4 }}>
                  <b>{c.title}</b>
                  <span className="small muted">{CATEGORY[c.category]} · {frequency(c.frequency_per_week)}{c.description ? ` · ${c.description}` : ""}</span>
                </div>
                {c.joined && uc ? (
                  <span className="row" style={{ gap: 8 }}>
                    <span className="chip">참여 중</span>
                    <button className="link-btn small muted" onClick={() => setConfirm(uc)}>그만두기</button>
                  </span>
                ) : (
                  <button className="btn sm ghost" onClick={() => join(c)}>참여하기</button>
                )}
              </div>
            );
          })}
        </div>

        <aside className="stack">
          <section className="card primary stack">
            <span className="small muted">이번 주 달성률</span>
            <span className="big">{rate}%</span>
            <span className="small muted">월~오늘 해야 할 {week?.required ?? 0}번 중 {week?.achieved ?? 0}번 달성</span>
          </section>
          <section className="card stack">
            <h2 className="h3">연속 달성</h2>
            {mine.length === 0 && <span className="small muted">참여 중인 챌린지가 없어요.</span>}
            {mine.map((m) => {
              const goal = m.streak_unit === "DAY" ? ([7, 21, 66].find((d) => d > m.current_streak) ?? 66) : null;
              return (
                <div key={m.id} className="between">
                  <span className="stack-sm" style={{ gap: 2 }}>
                    <b className="small">{m.challenge.title}</b>
                    <span className="tiny muted">{goal ? `배지까지 ${goal - m.current_streak}일` : `주 ${m.challenge.frequency_per_week}회 채운 주`}</span>
                  </span>
                  <span className="chip"><Icon name="fire" size={14} />{m.current_streak}{m.streak_unit === "DAY" ? "일" : "주"}</span>
                </div>
              );
            })}
          </section>
        </aside>
      </div>

      {confirm && (
        <div className="overlay" role="dialog" aria-modal="true" aria-labelledby="quit-title" onClick={() => setConfirm(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2 id="quit-title" className="h2">'{confirm.challenge.title}'를 그만둘까요?</h2>
            <p className="muted">지금까지의 기록은 남아요. 나중에 다시 참여할 수 있어요.</p>
            <div className="row">
              <button className="btn line" style={{ flex: 1 }} onClick={() => setConfirm(null)}>계속하기</button>
              <button className="btn danger" style={{ flex: 1 }} onClick={() => quit(confirm)}>그만두기</button>
            </div>
          </div>
        </div>
      )}
      <Toast text={toast} onDone={() => setToast(null)} />
    </Layout>
  );
}
