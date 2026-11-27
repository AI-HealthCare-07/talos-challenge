import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { Layout, Loading, Toast } from "../components/Layout";
import { DISEASE } from "../format";
import type { Disease, ModelVersion } from "../types";

// 관리자: 모델 버전 목록·재학습 요청·ACTIVE 교체 (REQ-FDBK-003·004)
export default function Admin() {
  const { user } = useAuth();
  const [items, setItems] = useState<ModelVersion[] | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const load = useCallback(() => api<{ items: ModelVersion[] }>("/admin/model-versions").then((r) => setItems(r.items)), []);

  useEffect(() => {
    if (!user?.is_admin) return;
    load();
    const t = setInterval(load, 5000); // 학습 중 상태 갱신
    return () => clearInterval(t);
  }, [user, load]);

  if (!user?.is_admin) return <Navigate to="/home" replace />;
  if (!items) return <Layout><Loading /></Layout>;

  const retrain = async (disease: Disease) => {
    try {
      await api("/admin/model-versions", { method: "POST", body: { disease, algorithm: "LIGHTGBM" } });
      setToast(`${DISEASE[disease]} 재학습을 시작했어요`);
      load();
    } catch (e) {
      setToast(e instanceof ApiError ? e.message : "요청하지 못했어요");
    }
  };
  const activate = async (id: number) => {
    try {
      await api(`/admin/model-versions/${id}`, { method: "PATCH", body: { status: "ACTIVE" } });
      setToast("서비스 모델을 바꿨어요");
      load();
    } catch (e) {
      setToast(e instanceof ApiError ? e.message : "바꾸지 못했어요");
    }
  };

  return (
    <Layout>
      <div className="between wrap">
        <div className="stack-sm">
          <h1 className="title">모델 관리</h1>
          <p className="muted">재학습 = 원본 학습 세트 + 모델 개선에 동의한 회원의 검진 피드백 · 고정 test 세트 AUC +0.005 이상 & Recall 기존 이상이면 자동 교체</p>
        </div>
        <div className="row">
          <button className="btn sm" onClick={() => retrain("DIABETES")}>당뇨 재학습</button>
          <button className="btn sm ghost" onClick={() => retrain("HYPERTENSION")}>고혈압 재학습</button>
        </div>
      </div>
      <div className="card" style={{ overflowX: "auto", padding: 0 }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 14 }}>
          <thead>
            <tr style={{ background: "var(--soft)", textAlign: "left" }}>
              {["질환", "버전", "알고리즘", "상태", "AUC", "Recall", "F1", "피드백 행", "학습 시각", ""].map((h) => <th key={h} style={{ padding: "12px 14px" }}>{h}</th>)}
            </tr>
          </thead>
          <tbody>
            {items.map((m) => (
              <tr key={m.id} style={{ borderTop: "1px solid var(--line)" }}>
                <td style={{ padding: "12px 14px" }}>{DISEASE[m.disease]}</td>
                <td style={{ padding: "12px 14px" }}><b>{m.version}</b></td>
                <td style={{ padding: "12px 14px" }}>{m.algorithm}</td>
                <td style={{ padding: "12px 14px" }}><span className={`chip ${m.status === "ACTIVE" ? "solid" : "line"}`}>{m.status}</span></td>
                <td style={{ padding: "12px 14px" }}>{m.auc?.toFixed(4) ?? "-"}</td>
                <td style={{ padding: "12px 14px" }}>{m.recall?.toFixed(4) ?? "-"}</td>
                <td style={{ padding: "12px 14px" }}>{m.f1?.toFixed(4) ?? "-"}</td>
                <td style={{ padding: "12px 14px" }}>{m.feedback_rows ?? 0}</td>
                <td style={{ padding: "12px 14px" }} className="small muted">{m.trained_at ? new Date(m.trained_at).toLocaleString("ko-KR") : "-"}</td>
                <td style={{ padding: "12px 14px" }}>
                  {m.status === "READY" || m.status === "RETIRED" ? <button className="btn sm ghost" onClick={() => activate(m.id)}>서비스에 적용</button> : m.error_message ? <span className="tiny err-text">{m.error_message}</span> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Toast text={toast} onDone={() => setToast(null)} />
    </Layout>
  );
}
