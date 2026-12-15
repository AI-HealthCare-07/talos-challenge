import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, ApiError, streamPrediction } from "../api";
import { useAuth } from "../auth";
import { FocusPage } from "../components/Layout";
import { Icon } from "../components/Icon";
import type { Prediction } from "../types";

const STEPS = ["답변 저장", "위험도 계산", "위험 요인 정리"];

// 05 AI 분석 중 — AI 워커 진행 상황을 SSE로 받아 단계 표시, 끝나면 06 결과로 이동 (14-② 실패 상태 포함)
export default function Analyzing() {
  const { id } = useParams();
  const nav = useNavigate();
  const { user } = useAuth();
  const [step, setStep] = useState(1);
  const [failed, setFailed] = useState<string | null>(null);
  const [slow, setSlow] = useState(false);
  const [pid, setPid] = useState(Number(id));
  const done = useRef(false);

  useEffect(() => {
    done.current = false;
    setFailed(null);
    setStep(1);
    const ctrl = new AbortController();
    const slowTimer = setTimeout(() => setSlow(true), 8000);
    const finish = async () => {
      if (done.current) return;
      done.current = true;
      const p = await api<Prediction>(`/predictions/${pid}`);
      const isFirst = (await api<{ total: number }>("/surveys", { query: { size: 1 } })).total <= 1;
      nav(`/result/${p.id}`, { replace: true, state: { first: isFirst } });
    };
    streamPrediction(
      pid,
      (event, data) => {
        if (event === "progress") setStep(Math.max(1, Number(data.step)));
        if (event === "done") finish();
        if (event === "failed") setFailed(String(data.error_detail || "분석 중 문제가 생겼어요."));
      },
      ctrl.signal,
    ).catch(async () => {
      // 스트림이 끊기면 상태를 직접 확인(폴링)
      for (let i = 0; i < 60 && !ctrl.signal.aborted && !done.current; i++) {
        const p = await api<Prediction>(`/predictions/${pid}`).catch(() => null);
        if (p?.status === "DONE") return finish();
        if (p?.status === "FAILED") return setFailed(p.error_detail || "분석 중 문제가 생겼어요.");
        await new Promise((r) => setTimeout(r, 1000));
      }
    });
    return () => {
      ctrl.abort();
      clearTimeout(slowTimer);
    };
  }, [pid, nav]);

  const retry = async () => {
    try {
      const r = await api<{ prediction_id: number }>(`/predictions/${pid}/retry`, { method: "POST" });
      setSlow(false);
      setPid(r.prediction_id);
    } catch (e) {
      setFailed(e instanceof ApiError ? e.message : "다시 요청하지 못했어요.");
    }
  };

  return (
    <FocusPage right={<span />}>
      <div className="stack" style={{ alignItems: "center", textAlign: "center", gap: 28, paddingTop: 40 }}>
        {failed ? (
          <>
            <span className="avatar" style={{ width: 64, height: 64, fontSize: 28 }}>!</span>
            <h1 className="title">분석이 평소보다 오래 걸려요</h1>
            <p className="muted">{failed}<br />답변은 저장돼 있어요. 다시 분석하면 같은 답으로 계산해요.</p>
            <button className="btn" onClick={retry}>다시 분석하기</button>
          </>
        ) : (
          <>
            <div className="spin" role="progressbar" aria-label="분석 중" />
            <h1 className="title">AI가 {user?.nickname ?? ""}님의 생활습관을<br />분석하고 있어요</h1>
            <p className="muted">보통 3초 안에 끝나요. 끝나면 결과 화면으로 자동으로 넘어가요.</p>
            <ol className="stack" style={{ listStyle: "none", padding: 0, width: "100%", maxWidth: 360, textAlign: "left" }}>
              {STEPS.map((s, i) => {
                const cur = Math.max(step, 2); // 워커 1·2단계 → 계산 중, 3단계 → 정리 중
                const state = i < cur - 1 ? "완료" : i === cur - 1 ? "진행 중" : "대기";
                const on = state !== "대기";
                return (
                  <li key={s} className="between card" style={{ padding: "14px 18px", borderColor: on ? "var(--primary)" : undefined }}>
                    <span className="row" style={{ gap: 10 }}>
                      <span className={`check ${state === "완료" ? "on" : ""}`} style={{ width: 28, height: 28 }}>
                        {state === "완료" && <Icon name="check" size={16} color="#fff" width={2.4} />}
                      </span>
                      <b>{s}</b>
                    </span>
                    <span className="small muted">{state}</span>
                  </li>
                );
              })}
            </ol>
            {slow && <p className="small muted">조금 더 걸리고 있어요. 창을 닫지 말고 기다려 주세요.</p>}
          </>
        )}
      </div>
    </FocusPage>
  );
}
