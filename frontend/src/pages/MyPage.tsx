import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { Layout, Toast } from "../components/Layout";
import { md } from "../format";

// 13 마이페이지 — 닉네임·키 수정, 모델 개선 동의, 로그아웃, 회원 탈퇴(비밀번호 확인)
export default function MyPage() {
  const nav = useNavigate();
  const { user, reload, logout } = useAuth();
  const [nickname, setNickname] = useState(user?.nickname ?? "");
  const [height, setHeight] = useState(user?.height_cm ? String(user.height_cm) : "");
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [del, setDel] = useState(false);
  const [pw, setPw] = useState("");
  const [delErr, setDelErr] = useState<string | null>(null);
  if (!user) return null;

  const save = async (body: Record<string, unknown>) => {
    setError(null);
    try {
      await api("/users/me", { method: "PATCH", body });
      await reload();
      setToast("저장했어요");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "저장하지 못했어요.");
    }
  };

  const withdraw = async () => {
    try {
      await api("/users/me", { method: "DELETE", body: { password: pw } });
      await logout();
      nav("/", { replace: true });
    } catch (e) {
      setDelErr(e instanceof ApiError ? e.message : "탈퇴하지 못했어요.");
    }
  };

  return (
    <Layout>
      <div className="stack-sm">
        <h1 className="title">마이페이지</h1>
        <p className="muted">{user.email} · {md(user.created_at)} 가입</p>
      </div>
      <div className="grid-2" style={{ alignItems: "start" }}>
        <section className="card stack">
          <h2 className="h3">내 정보</h2>
          <div className="field">
            <label htmlFor="nick">닉네임</label>
            <input id="nick" className="input" value={nickname} maxLength={20} onChange={(e) => setNickname(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="h">키 (cm)</label>
            <input id="h" className="input" inputMode="decimal" value={height} onChange={(e) => setHeight(e.target.value.replace(/[^0-9.]/g, ""))} />
            <span className="tiny muted">100~230 · 다음 설문에 미리 채워져요. 나이대·성별은 설문 답변으로 관리해요.</span>
          </div>
          {error && <span className="err-text" role="alert">{error}</span>}
          <button className="btn" style={{ alignSelf: "flex-start" }} onClick={() => save({ nickname, height_cm: height ? Number(height) : null })}>저장</button>
        </section>
        <div className="stack">
          <section className="card stack">
            <h2 className="h3">동의 관리</h2>
            <label className="between" style={{ cursor: "pointer" }}>
              <span className="stack-sm" style={{ gap: 2 }}>
                <b className="small">모델 개선에 내 답변 활용 (선택)</b>
                <span className="tiny muted">동의한 분의 검진 피드백만 재학습에 써요</span>
              </span>
              <input type="checkbox" checked={user.agree_model_training} onChange={(e) => save({ agree_model_training: e.target.checked })} style={{ width: 22, height: 22, accentColor: "#5652C8" }} />
            </label>
          </section>
          <section className="card stack">
            <button className="btn line" onClick={async () => { await logout(); nav("/", { replace: true }); }}>로그아웃</button>
            <button className="link-btn small" style={{ color: "var(--danger)" }} onClick={() => setDel(true)}>회원 탈퇴</button>
          </section>
        </div>
      </div>
      {del && (
        <div className="overlay" role="dialog" aria-modal="true" aria-labelledby="del-title" onClick={() => setDel(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2 id="del-title" className="h2">정말 탈퇴할까요?</h2>
            <p className="muted small">설문·예측 결과·기록·챌린지 등 건강 데이터를 바로 지우고 되돌릴 수 없어요.</p>
            <input type="password" className="input" placeholder="비밀번호 확인" value={pw} onChange={(e) => setPw(e.target.value)} aria-label="비밀번호 확인" />
            {delErr && <span className="err-text">{delErr}</span>}
            <div className="row">
              <button className="btn line" style={{ flex: 1 }} onClick={() => setDel(false)}>취소</button>
              <button className="btn danger" style={{ flex: 1 }} disabled={!pw} onClick={withdraw}>탈퇴하기</button>
            </div>
          </div>
        </div>
      )}
      <Toast text={toast} onDone={() => setToast(null)} />
    </Layout>
  );
}
