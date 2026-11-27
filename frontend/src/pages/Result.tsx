import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { Gauge } from "../components/Gauge";
import { Layout, Loading, ErrorBox, Toast } from "../components/Layout";
import { DISEASE, md } from "../format";
import type { Disease, Prediction, Projection } from "../types";

// 06 위험도 결과 — 반원 게이지 2개, TOP3(질환 탭), 12주 예상, 검진 비교 피드백, 진단됨(14-③) 상태
export default function Result() {
  const { id } = useParams();
  const { state } = useLocation() as { state: { first?: boolean } | null };
  const { user } = useAuth();
  const [p, setP] = useState<Prediction | null>(null);
  const [proj, setProj] = useState<Projection | null>(null);
  const [tab, setTab] = useState<Disease>("DIABETES");
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    const path = id ? `/predictions/${id}` : "/predictions/latest";
    api<Prediction>(path)
      .then((r) => {
        setP(r);
        const dia = r.results.find((x) => x.disease === "DIABETES");
        if (dia?.level === "DIAGNOSED") setTab("HYPERTENSION");
        return api<Projection>(`/predictions/${r.id}/projection`).then(setProj).catch(() => null);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "결과를 불러오지 못했어요."));
  }, [id]);

  if (error) return <Layout><ErrorBox message={error} /><Link to="/survey" className="btn" style={{ alignSelf: "flex-start" }}>설문하러 가기</Link></Layout>;
  if (!p) return <Layout><Loading /></Layout>;

  const current = p.results.find((r) => r.disease === tab)!;
  const date = p.completed_at ? md(p.completed_at) : "";
  return (
    <Layout>
      <div className="stack-sm">
        <span className="small muted">{date} 설문 결과</span>
        <div className="between wrap">
          <h1 className="title">{user?.nickname}님의 위험도 예보</h1>
          {p.lifestyle_type && <span className="chip solid">생활습관 유형 · {p.lifestyle_type}</span>}
        </div>
      </div>

      <div className="grid-2">
        {p.results.map((r) => (
          <div key={r.disease} className="card" style={{ display: "flex", justifyContent: "center", padding: 28 }}>
            {r.level === "DIAGNOSED" ? (
              <div className="stack" style={{ alignItems: "center", textAlign: "center", justifyContent: "center" }}>
                <span className="chip">{DISEASE[r.disease]} · 진단됨</span>
                <b className="h2">{DISEASE[r.disease]}은 이미 진단받으셨어요</b>
                <p className="small muted">발병 위험도 대신 관리에 도움 되는 챌린지를 안내해요.<br />치료는 의료진과 상의해 주세요.</p>
              </div>
            ) : (
              <Gauge value={r.risk} level={r.level} label={`${DISEASE[r.disease]} ${r.disease === "DIABETES" ? "발병 " : ""}위험도`} />
            )}
          </div>
        ))}
      </div>
      <p className="tiny muted">같은 생활습관 답을 한 25만 명의 데이터로 추정한 값이에요 · 낮음 30% 미만 · 보통 30~60% · 높음 60% 이상</p>

      <div className="grid-2" style={{ alignItems: "start" }}>
        <section className="card stack">
          <div className="between wrap">
            <h2 className="h2">위험도를 올린 요인 TOP 3</h2>
            <div className="seg" role="tablist">
              {p.results.map((r) => (
                <button key={r.disease} role="tab" aria-selected={tab === r.disease} className={tab === r.disease ? "on" : ""} onClick={() => setTab(r.disease)}>
                  {DISEASE[r.disease]}
                </button>
              ))}
            </div>
          </div>
          <p className="small muted">바꿀 수 있는 생활습관만 골랐어요 · 고른 요인 합 100% 기준</p>
          {current.top_factors.length === 0 ? (
            <p className="notice">{current.level === "DIAGNOSED" ? "진단받은 질환은 요인 대신 관리 챌린지를 보여드려요." : "바꿀 수 있는 생활습관 중 위험한 쪽에 있는 요인이 없어요. 지금 습관을 이어가세요!"}</p>
          ) : (
            <ol className="stack" style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {current.top_factors.map((f, i) => (
                <li key={f.feature} className="stack-sm">
                  <div className="between">
                    <span className="row" style={{ gap: 12 }}>
                      <span className="avatar" style={{ width: 32, height: 32, fontSize: 14 }}>{i + 1}</span>
                      <b>{f.label}</b>
                    </span>
                    <span className="small muted">기여 <b style={{ color: "var(--primary)" }}>{Math.round(f.contribution_pct)}%</b></span>
                  </div>
                  <div className="bar"><span style={{ width: `${f.contribution_pct}%` }} /></div>
                </li>
              ))}
            </ol>
          )}
        </section>

        <div className="stack">
          {proj && proj.results.length > 0 && (
            <section className="card soft stack">
              <h2 className="h3">추천 챌린지를 {proj.weeks}주 지키면</h2>
              {proj.results.map((r) => (
                <div key={r.disease} className="between">
                  <span>{DISEASE[r.disease]}</span>
                  <b>{Math.round(r.now)}% → <span style={{ color: "var(--primary)" }}>{Math.round(r.expected)}%</span></b>
                </div>
              ))}
              <p className="tiny muted">가정: {proj.assumptions.join(" · ")}</p>
            </section>
          )}
          <Feedback predictionId={p.id} onSent={setToast} />
        </div>
      </div>

      <div className="row wrap">
        {state?.first ? (
          <Link to={`/challenges/recommended/${p.id}`} className="btn">위험도 낮추는 챌린지 보기</Link>
        ) : (
          <Link to="/home" className="btn">홈으로</Link>
        )}
        <Link to="/challenges" className="btn ghost">챌린지 둘러보기</Link>
      </div>
      <p className="tiny muted">{p.disclaimer}</p>
      <Toast text={toast} onDone={() => setToast(null)} />
    </Layout>
  );
}

function Feedback({ predictionId, onSent }: { predictionId: number; onSent: (t: string) => void }) {
  const [sim, setSim] = useState<"SIMILAR" | "DIFFERENT" | "UNKNOWN" | null>(null);
  const [dx, setDx] = useState({ dia: false, hyp: false, none: false });
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const send = async () => {
    try {
      await api(`/predictions/${predictionId}/feedback`, {
        method: "POST",
        body: {
          similarity: sim,
          diagnosed_diabetes: sim === "UNKNOWN" ? null : dx.none ? false : dx.dia || (dx.hyp ? false : null),
          diagnosed_hypertension: sim === "UNKNOWN" ? null : dx.none ? false : dx.hyp || (dx.dia ? false : null),
        },
      });
      setSent(true);
      onSent("고마워요. 모델 개선에 쓰여요");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "보내지 못했어요.");
    }
  };
  if (sent) return <section className="card stack-sm"><b>검진 결과를 알려 주셔서 고마워요</b><span className="small muted">모델 개선 활용에 동의한 경우만 재학습에 쓰여요.</span></section>;
  return (
    <section className="card stack">
      <h2 className="h3">최근 건강검진 결과와 비슷한가요?</h2>
      <div className="row wrap" style={{ gap: 8 }}>
        {([["SIMILAR", "비슷해요"], ["DIFFERENT", "달라요"], ["UNKNOWN", "모르겠어요"]] as const).map(([v, l]) => (
          <button key={v} className={`btn sm ${sim === v ? "" : "line"}`} onClick={() => setSim(v)} aria-pressed={sim === v}>{l}</button>
        ))}
      </div>
      {sim && sim !== "UNKNOWN" && (
        <div className="stack-sm">
          <span className="small muted">검진에서 진단받은 게 있나요? (선택)</span>
          <div className="row wrap" style={{ gap: 8 }}>
            {([["dia", "당뇨"], ["hyp", "고혈압"], ["none", "없음"]] as const).map(([k, l]) => (
              <button key={k} className={`chip ${dx[k] ? "solid" : "line"}`} style={{ border: 0, cursor: "pointer", padding: "8px 14px" }} aria-pressed={dx[k]}
                onClick={() => setDx(k === "none" ? { dia: false, hyp: false, none: !dx.none } : { ...dx, [k]: !dx[k], none: false })}>
                {l}
              </button>
            ))}
          </div>
        </div>
      )}
      {error && <span className="err-text">{error}</span>}
      <button className="btn sm" style={{ alignSelf: "flex-start" }} disabled={!sim} onClick={send}>보내기</button>
    </section>
  );
}
