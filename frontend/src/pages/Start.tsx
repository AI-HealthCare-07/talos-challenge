import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../auth";
import { Brand, Icon } from "../components/Icon";

// 01 시작 화면 — 가입 없이 바로 설문
export default function Start() {
  const { user } = useAuth();
  if (user) return <Navigate to="/home" replace />;
  return (
    <div className="focus-page">
      <div className="focus-board" style={{ padding: "28px 36px 48px", gap: 40 }}>
        <div className="between"><Brand size={22} /><span className="small row" style={{ gap: 12 }}><Link to="/login" style={{ fontWeight: 700 }}>로그인</Link><Link to="/concern" style={{ fontWeight: 700 }}>회원가입</Link></span></div>
        <div className="grid-2" style={{ alignItems: "center", gap: 40 }}>
          <div className="stack" style={{ gap: 24, maxWidth: 560 }}>
            <span className="chip" style={{ alignSelf: "flex-start" }}>설문 1~2분 → 결과 보기 전에 가입 · 무료</span>
            <h1 style={{ fontSize: "clamp(32px, 5vw, 48px)", fontWeight: 800, letterSpacing: -1.2, lineHeight: 1.2 }}>
              당뇨·고혈압,<br />지금 내 위험도는?
            </h1>
            <p className="muted" style={{ fontSize: 17, lineHeight: 1.7 }}>
              생활습관 질문에 답하면 미국 CDC 건강 설문 25만 명 데이터로 학습한 AI가 위험도를 알려 드려요.
              그다음엔 위험도를 낮추는 작은 챌린지를 함께 해요.
            </p>
            <div className="row wrap">
              <Link to="/concern" className="btn" style={{ minWidth: 220 }}>내 위험도 확인하기 <Icon name="chev" size={18} /></Link>
              <Link to="/login" className="btn ghost">로그인</Link>
            </div>
            <p className="tiny muted">이 서비스는 의학적 진단을 대신하지 않아요.</p>
          </div>
          <div className="stack">
            <div className="card primary stack" style={{ padding: 32, gap: 12 }}>
              <span className="small muted">우리나라 30세 이상 성인</span>
              <div style={{ fontSize: 30, fontWeight: 800, lineHeight: 1.35 }}>10명 중 4명(41.1%)이<br />당뇨 전단계예요</div>
              <span className="small muted">대부분은 증상이 없어 모르고 지나가요.</span>
              <span className="tiny muted">출처: 대한당뇨병학회 Diabetes Fact Sheet in Korea 2024</span>
            </div>
            <div className="grid-3">
              {[["보여준다", "내 위험도 예측"], ["바꾸게 한다", "맞춤 챌린지"], ["다시 보여준다", "주간 변화 추이"]].map(([a, b]) => (
                <div key={a} className="card soft stack-sm" style={{ padding: 18 }}>
                  <b style={{ color: "var(--primary)" }}>{a}</b>
                  <span className="small muted">{b}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
