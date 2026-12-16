import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { FocusPage } from "../components/Layout";
import { clearAnswers, loadAnswers, submitSurvey } from "../survey";

// 12 로그인 — 5번 틀리면 10분 잠금(서버 메시지 그대로 표시)
export default function Login() {
  const nav = useNavigate();
  const { user, login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  if (user) return <Navigate to="/home" replace />;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSending(true);
    setError(null);
    try {
      const r = await api<{ access_token: string }>("/auth/login", { method: "POST", body: { email, password } });
      await login(r.access_token);
      const saved = loadAnswers();
      if (Object.keys(saved).length > 5) {
        // 설문만 하고 로그인한 경우: 첫 설문이 없으면 제출
        try {
          const id = await submitSurvey("INITIAL", saved);
          clearAnswers();
          return nav(`/loading/${id}`, { replace: true });
        } catch {
          clearAnswers();
        }
      }
      nav("/home", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "로그인하지 못했어요.");
      setSending(false);
    }
  };

  return (
    <FocusPage back="/">
      <div className="stack-sm">
        <h1 className="title">다시 오셨네요</h1>
        <p className="muted">이메일과 비밀번호로 로그인해요.</p>
      </div>
      <form className="stack" onSubmit={submit}>
        <div className="field">
          <label htmlFor="email">이메일</label>
          <input id="email" type="email" autoComplete="email" className="input" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="pw">비밀번호</label>
          <input id="pw" type="password" autoComplete="current-password" className={`input ${error ? "err" : ""}`} value={password} onChange={(e) => setPassword(e.target.value)} required />
        </div>
        {error && <p className="notice" role="alert" style={{ color: "var(--danger)" }}>{error}</p>}
        <button className="btn block" disabled={sending}>{sending ? "로그인 중…" : "로그인"}</button>
      </form>
      <p className="small muted" style={{ textAlign: "center" }}>처음이신가요? <Link to="/concern" style={{ fontWeight: 700 }}>회원가입</Link> (설문 1~2분에 답한 뒤 가입해요)</p>
    </FocusPage>
  );
}
