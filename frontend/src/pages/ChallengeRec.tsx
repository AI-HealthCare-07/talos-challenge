import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { Layout, Loading, ErrorBox } from "../components/Layout";
import { Icon } from "../components/Icon";
import { CATEGORY, frequency } from "../format";
import type { ChallengeItem } from "../types";

interface Rec { challenge: ChallengeItem; matched_factor: string | null; reason: string }

// 07 맞춤 챌린지 추천 — TOP3 순서로 3개, 눌러서 빼기, 한 번에 시작
export default function ChallengeRec() {
  const { id } = useParams();
  const nav = useNavigate();
  const [items, setItems] = useState<Rec[] | null>(null);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api<{ items: Rec[] }>("/challenges/recommended", { query: { prediction_id: id } })
      .then((r) => {
        setItems(r.items);
        setPicked(new Set(r.items.filter((x) => !x.challenge.joined).map((x) => x.challenge.id)));
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "추천을 불러오지 못했어요."));
  }, [id]);

  const start = async () => {
    setSending(true);
    try {
      for (const cid of picked) {
        await api("/user-challenges", { method: "POST", body: { challenge_id: cid, source: "RECOMMENDED" } }).catch((e) => {
          if (!(e instanceof ApiError && e.code === "CHALLENGE_ALREADY_JOINED")) throw e;
        });
      }
      nav("/home", { replace: true });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "참여하지 못했어요.");
      setSending(false);
    }
  };

  if (!items) return <Layout>{error ? <ErrorBox message={error} /> : <Loading />}</Layout>;
  return (
    <Layout>
      <div className="stack-sm">
        <h1 className="title">위험 요인 TOP3에 맞춰 챌린지 {items.length}개를 골랐어요</h1>
        <p className="muted">하고 싶지 않은 건 눌러서 빼세요. 나중에 챌린지 메뉴에서 더 고를 수 있어요(동시에 최대 5개).</p>
      </div>
      <div className="stack">
        {items.map((r) => {
          const on = picked.has(r.challenge.id);
          const c = r.challenge;
          return (
            <button key={c.id} className={`option ${on ? "on" : ""}`} style={{ minHeight: 96, padding: "18px 22px" }} disabled={c.joined}
              aria-pressed={on} onClick={() => { const n = new Set(picked); if (on) n.delete(c.id); else n.add(c.id); setPicked(n); }}>
              <span className="stack-sm" style={{ gap: 4 }}>
                <b style={{ fontSize: 17, color: "var(--ink)" }}>{c.title}</b>
                <span className="small muted">
                  {CATEGORY[c.category]} · {frequency(c.frequency_per_week)} · {c.goal_type === "NUMBER" ? "기록하면 자동 인증" : "탭 한 번 인증"}
                </span>
                <span className="small" style={{ color: "var(--primary)" }}>{c.joined ? "이미 참여 중이에요" : r.reason}</span>
              </span>
              <span className={`check ${on ? "on" : ""}`}>{on && <Icon name="check" color="#fff" width={2.4} />}</span>
            </button>
          );
        })}
      </div>
      {error && <span className="err-text" role="alert">{error}</span>}
      <div className="between wrap card soft">
        <span className="small muted">{picked.size}개 선택됨 · 내일부터가 아니라 오늘부터 시작해요</span>
        <button className="btn" disabled={sending} onClick={start}>{picked.size ? `${picked.size}개로 시작하기` : "나중에 고를게요"}</button>
      </div>
    </Layout>
  );
}
