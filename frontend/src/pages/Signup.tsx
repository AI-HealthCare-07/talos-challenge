import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { FocusPage } from "../components/Layout";
import { Icon } from "../components/Icon";
import { clearAnswers, loadAnswers, submitSurvey } from "../survey";

// 04 회원가입 — 설문을 끝낸 뒤 결과 직전에 가입, 가입 즉시 로그인 → 설문 제출 → 분석 화면
export default function Signup() {
  const nav = useNavigate();
  const { login } = useAuth();
  const [form, setForm] = useState({ email: "", password: "", nickname: "" });
  const [agree, setAgree] = useState({ terms: false, health: false, training: false });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [sending, setSending] = useState(false);
  const hasSurvey = Object.keys(loadAnswers()).length > 5;

  const checkEmail = async () => {
    if (!form.email.includes("@")) return;
    try {
      const r = await api<{ available: boolean }>("/auth/email/check", { query: { email: form.email } });
      setErrors((e) => ({ ...e, email: r.available ? "" : "이미 가입된 이메일이에요." }));
    } catch (e) {
      if (e instanceof ApiError) setErrors((x) => ({ ...x, email: e.message }));
    }
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSending(true);
    setErrors({});
    try {
      const r = await api<{ access_token: string }>("/auth/signup", {
        method: "POST",
        body: { ...form, agree_terms: agree.terms, agree_health_data: agree.health, agree_model_training: agree.training },
      });
      await login(r.access_token);
      if (hasSurvey) {
        const id = await submitSurvey("INITIAL", loadAnswers());
        clearAnswers();
        nav(`/loading/${id}`, { replace: true });
      } else nav("/concern", { replace: true });
    } catch (err) {
      if (err instanceof ApiError) setErrors({ [err.field || "form"]: err.message });
      setSending(false);
    }
  };

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <FocusPage back={hasSurvey ? "/survey" : "/"}>
      {hasSurvey && <span className="chip" style={{ alignSelf: "flex-start" }}><Icon name="check" size={16} /> 설문 완료!</span>}
      <div className="stack-sm">
        <h1 className="title">결과를 저장할 계정을 만들어요</h1>
        <p className="muted">나이대·성별은 설문에서 받았으니 다시 묻지 않아요. 가입하면 방금 답한 설문이 이 계정에 저장돼요.</p>
      </div>
      <div className="notice">
        <b style={{ color: "var(--ink)" }}>건강 정보는 이렇게 지켜요</b><br />
        비밀번호는 암호화해 저장해요 · 탈퇴하면 설문·기록을 바로 지워요 · 모델 개선 활용은 동의한 분만 해요
      </div>
      <form className="stack" onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor="email">이메일</label>
          <input id="email" type="email" autoComplete="email" className={`input ${errors.email ? "err" : ""}`} value={form.email} onChange={set("email")} onBlur={checkEmail} required />
          {errors.email && <span className="err-text">{errors.email}</span>}
        </div>
        <div className="field">
          <label htmlFor="password">비밀번호</label>
          <input id="password" type="password" autoComplete="new-password" className={`input ${errors.password ? "err" : ""}`} value={form.password} onChange={set("password")} required />
          <span className={errors.password ? "err-text" : "tiny muted"}>{errors.password || "영문·숫자·특수문자를 섞어 8자 이상"}</span>
        </div>
        <div className="field">
          <label htmlFor="nickname">닉네임</label>
          <input id="nickname" autoComplete="nickname" className={`input ${errors.nickname ? "err" : ""}`} value={form.nickname} onChange={set("nickname")} maxLength={20} required />
          {errors.nickname && <span className="err-text">{errors.nickname}</span>}
        </div>
        <div className="stack-sm">
          {([
            ["terms", "[필수] 서비스 이용약관 동의"],
            ["health", "[필수] 건강정보(민감정보) 수집·이용 동의 — 위험도 계산과 챌린지 추천에만 써요"],
            ["training", "[선택] 모델 개선에 내 답변 활용 동의 — 안 해도 이용에 지장 없어요"],
          ] as const).map(([k, label]) => (
            <label key={k} className="row small" style={{ gap: 10, alignItems: "flex-start", cursor: "pointer" }}>
              <input type="checkbox" checked={agree[k]} onChange={(e) => setAgree({ ...agree, [k]: e.target.checked })} style={{ width: 20, height: 20, accentColor: "#5652C8", marginTop: 1 }} />
              <span>{label}</span>
            </label>
          ))}
          {(errors.agree_terms || errors.agree_health_data) && <span className="err-text">{errors.agree_terms || errors.agree_health_data}</span>}
        </div>
        {errors.form && <span className="err-text" role="alert">{errors.form}</span>}
        <button className="btn block" disabled={sending || !agree.terms || !agree.health || !form.email || !form.password || !form.nickname}>
          {sending ? "가입하는 중…" : "가입하고 내 결과 보기"}
        </button>
      </form>
      <p className="small muted" style={{ textAlign: "center" }}>이미 계정이 있나요? <Link to="/login" style={{ fontWeight: 700 }}>로그인</Link></p>
    </FocusPage>
  );
}
