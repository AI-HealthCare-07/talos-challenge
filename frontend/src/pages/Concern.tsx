import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FocusPage } from "../components/Layout";
import { Icon } from "../components/Icon";
import { loadAnswers, saveAnswers } from "../survey";

const OPTIONS = [
  ["DIABETES", "당뇨", "혈당이 걱정돼요"],
  ["HYPERTENSION", "고혈압", "혈압이 걱정돼요"],
  ["BOTH", "둘 다", "두 가지 모두 볼래요"],
  ["UNKNOWN", "잘 모르겠어요", "일단 확인해 볼래요"],
] as const;

// 02 걱정되는 질환 고르기
export default function Concern() {
  const nav = useNavigate();
  const [value, setValue] = useState<string | null>((loadAnswers().concern as string) ?? null);
  return (
    <FocusPage back="/">
      <span className="small muted">시작 · 질문 22개 중 0</span>
      <div className="bar"><span style={{ width: "4%" }} /></div>
      <div className="stack-sm">
        <h1 className="title">어떤 게 가장 걱정되세요?</h1>
        <p className="muted">고른 질환을 결과와 홈에서 먼저 보여 드려요. 계산은 둘 다 해요.</p>
      </div>
      <div className="stack" role="radiogroup">
        {OPTIONS.map(([v, title, sub]) => (
          <button key={v} role="radio" aria-checked={value === v} className={`option ${value === v ? "on" : ""}`} onClick={() => setValue(v)}>
            <span><b>{title}</b><br /><span className="small muted">{sub}</span></span>
            {value === v && <Icon name="check" />}
          </button>
        ))}
      </div>
      <button className="btn block" disabled={!value} onClick={() => { saveAnswers({ ...loadAnswers(), concern: value }); nav("/survey"); }}>
        다음
      </button>
    </FocusPage>
  );
}
