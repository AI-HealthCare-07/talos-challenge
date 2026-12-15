import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { FocusPage } from "../components/Layout";
import { Icon } from "../components/Icon";
import { clearAnswers, loadAnswers, saveAnswers, submitSurvey, type Answers } from "../survey";
import type { Question } from "../types";

interface Props {
  kind: "INITIAL" | "WEEKLY";
}

// 03 생활습관 설문 / 03b 주간 재설문 — 한 화면에 한 질문, 답을 고르면 다음으로
export default function Survey({ kind }: Props) {
  const nav = useNavigate();
  const { user } = useAuth();
  const [questions, setQuestions] = useState<Question[] | null>(null);
  const [answers, setAnswers] = useState<Answers>(() => (kind === "INITIAL" ? loadAnswers() : {}));
  const [prev, setPrev] = useState<Answers>({});
  const [idx, setIdx] = useState(0);
  const [showWhy, setShowWhy] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api<{ questions: Question[] }>("/surveys/questions", { query: { survey_type: kind } })
      .then((r) => setQuestions(r.questions.filter((q) => q.key !== "concern")))
      .catch(() => setError("질문을 불러오지 못했어요."));
    if (kind === "WEEKLY") {
      // 지난 설문 값을 미리 채워 '지난 설문: 100kg'처럼 보여준다
      api<{ items: { id: number }[] }>("/surveys", { query: { size: 1 } })
        .then((r) => (r.items[0] ? api<{ answers: Answers }>(`/surveys/${r.items[0].id}`) : null))
        .then((d) => d && setPrev(Object.fromEntries(Object.entries(d.answers).map(([k, v]) => [k, typeof v === "boolean" ? Number(v) : v]))))
        .catch(() => undefined);
    }
  }, [kind]);

  const visible = useMemo(
    () => (questions ?? []).filter((q) => !q.show_if || String(answers[q.show_if.key]) === String(q.show_if.value)),
    [questions, answers],
  );
  const q = visible[idx];
  const total = visible.length;

  useEffect(() => {
    if (!q) return;
    const v = answers[q.key] ?? (kind === "WEEKLY" ? prev[q.key] : undefined);
    setDraft(v === undefined || v === null ? "" : String(v));
    setShowWhy(false);
    setError(null);
  }, [q, answers, prev, kind]);

  if (!questions) return <FocusPage back={-1}>{error ? <p className="err-text">{error}</p> : <div className="skeleton" />}</FocusPage>;

  const finish = async (final: Answers) => {
    if (kind === "INITIAL") saveAnswers(final);
    if (!user) return nav("/signup");
    setSending(true);
    try {
      const id = await submitSurvey(kind, final);
      if (kind === "INITIAL") clearAnswers();
      nav(`/loading/${id}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "제출하지 못했어요.");
      setSending(false);
    }
  };

  const answer = (value: number | string | null) => {
    const next = { ...answers, [q.key]: value };
    setAnswers(next);
    if (kind === "INITIAL") saveAnswers(next);
    const nextVisible = (questions ?? []).filter((x) => !x.show_if || String(next[x.show_if.key]) === String(x.show_if.value));
    if (idx + 1 >= nextVisible.length) finish(next);
    else setIdx(idx + 1);
  };

  const submitNumber = () => {
    const n = Number(draft);
    if (draft === "" || Number.isNaN(n)) return setError("숫자를 입력해 주세요.");
    if ((q.min !== null && n < q.min) || (q.max !== null && n > q.max)) {
      return setError(`${q.min}~${q.max} 사이로 입력해 주세요.`);
    }
    answer(q.input === "NUMBER" && q.key.endsWith("_kg") ? Math.round(n * 10) / 10 : n);
  };

  const selected = answers[q.key] ?? (kind === "WEEKLY" ? prev[q.key] : undefined);
  const progress = Math.round(((idx + 1) / total) * 100);
  const remain = Math.max(1, Math.round(((total - idx - 1) * 5) / 60));

  return (
    <FocusPage back={idx === 0 ? (kind === "INITIAL" ? "/concern" : "/home") : undefined} right={<span className="small muted">{kind === "WEEKLY" ? "주간 재설문" : `약 ${remain}분 남음`}</span>}>
      {idx > 0 && (
        <button className="back" onClick={() => setIdx(idx - 1)} style={{ alignSelf: "flex-start", marginTop: -16 }}>
          <Icon name="back" size={18} /> 이전 질문
        </button>
      )}
      <div className="stack-sm">
        <div className="between small muted">
          <span>질문 {idx + 1} / {total}{kind === "INITIAL" && ` · 필수 ${visible.filter((v) => v.required !== false).length} + 선택 ${visible.filter((v) => v.required === false).length}`}</span>
          <span>{progress}%</span>
        </div>
        <div className="bar"><span style={{ width: `${progress}%` }} /></div>
      </div>
      {kind === "WEEKLY" && idx === 0 && <span className="chip" style={{ alignSelf: "flex-start" }}>이번 주 몸 모의고사</span>}
      <div className="stack-sm">
        {!q.required && <span className="chip line" style={{ alignSelf: "flex-start" }}>선택</span>}
        <h1 className="title">{q.label}</h1>
        {kind === "WEEKLY" && prev[q.key] !== undefined && (
          <span className="small muted">지난 설문: {labelOf(q, prev[q.key])}</span>
        )}
      </div>

      {q.input === "NUMBER" || (q.input === "SCALE" && !q.options) ? (
        <form className="stack" onSubmit={(e) => { e.preventDefault(); submitNumber(); }}>
          <input
            className={`input ${error ? "err" : ""}`}
            inputMode="decimal"
            autoFocus
            value={draft}
            aria-label={q.label}
            aria-invalid={Boolean(error)}
            placeholder={q.min !== null ? `${q.min}~${q.max}` : ""}
            onChange={(e) => setDraft(e.target.value.replace(/[^0-9.]/g, ""))}
          />
          {error && <span className="err-text" role="alert">{error}</span>}
          <button className="btn block" disabled={sending}>다음</button>
        </form>
      ) : (
        <div className="stack" role="radiogroup">
          {q.options!.map((o) => (
            <button key={String(o.value)} role="radio" aria-checked={String(selected) === String(o.value)} className={`option ${String(selected) === String(o.value) ? "on" : ""}`} disabled={sending} onClick={() => answer(o.value)}>
              {o.label}
              {String(selected) === String(o.value) && <Icon name="check" />}
            </button>
          ))}
        </div>
      )}
      {!q.required && <button className="link-btn" onClick={() => answer(null)} style={{ alignSelf: "center" }}>건너뛰기 (비우면 평균값으로 계산해요)</button>}
      {error && q.input !== "NUMBER" && <span className="err-text" role="alert">{error}</span>}

      <div>
        <button className="link-btn small" onClick={() => setShowWhy(!showWhy)} aria-expanded={showWhy}>
          <Icon name="info" size={16} /> 왜 묻나요?
        </button>
        {showWhy && <p className="notice" style={{ marginTop: 8 }}>{q.why} 학습 데이터(CDC 건강 설문)와 같은 질문이라 답이 그대로 위험도 계산에 쓰여요.</p>}
      </div>
      <p className="tiny muted">
        {kind === "INITIAL"
          ? "답을 고르면 다음 질문으로 넘어가요 · 답변은 가입 전까지 이 브라우저에만 임시로 보관돼요(창을 닫으면 사라져요)"
          : "이번 주 질문 6개 · 나머지 15개 답은 지난 설문 그대로 써요"}
      </p>
    </FocusPage>
  );
}

function labelOf(q: Question, v: unknown): string {
  const o = q.options?.find((x) => String(x.value) === String(v));
  if (o) return o.label;
  return q.key === "weight_kg" ? `${v}kg` : String(v);
}
