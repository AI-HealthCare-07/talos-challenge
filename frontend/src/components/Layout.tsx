import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Brand, Icon } from "./Icon";

const MENU = [
  { to: "/home", label: "홈", icon: "home" },
  { to: "/challenges", label: "챌린지", icon: "flag" },
  { to: "/report", label: "리포트", icon: "chart" },
  { to: "/mypage", label: "마이페이지", icon: "user", short: "마이" },
];

/** 로그인 뒤 화면 공통 틀: 왼쪽 메뉴(PC) / 아래 탭 4개(모바일) — 주요 기능 1클릭 */
export function Layout({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [weeklyOpen, setWeeklyOpen] = useState<boolean | null>(null);

  useEffect(() => {
    api<{ next_weekly_available_at: string | null }>("/surveys", { query: { size: 1 } })
      .then((r) => setWeeklyOpen(!r.next_weekly_available_at || new Date(r.next_weekly_available_at) <= new Date()))
      .catch(() => setWeeklyOpen(null));
  }, []);

  return (
    <div className="shell">
      <div className="board">
        <nav className="side" aria-label="주 메뉴">
          <Link to="/home"><Brand /></Link>
          <Link to="/log" className="log-cta">
            <span>오늘<br />기록하기</span>
            <span className="plus"><Icon name="plus" size={22} color="#fff" width={2.2} /></span>
          </Link>
          <div className="menu">
            {MENU.map((m) => (
              <NavLink key={m.to} to={m.to} className={({ isActive }) => (isActive ? "active" : "")}>
                <Icon name={m.icon} />
                <span style={{ flex: 1 }}>{m.label}</span>
              </NavLink>
            ))}
            {user?.is_admin && (
              <NavLink to="/admin" className={({ isActive }) => (isActive ? "active" : "")}>
                <Icon name="shield" />
                <span style={{ flex: 1 }}>모델 관리</span>
              </NavLink>
            )}
          </div>
          <div style={{ flex: 1 }} />
          <div className="weekly">
            <small>월요일마다 6문항</small>
            <strong>이번 주<br />몸 모의고사</strong>
            <Link to="/survey/weekly" className="btn-white" aria-disabled={weeklyOpen === false}>
              {weeklyOpen === false ? "다음 주 월요일에 열려요" : "재설문하기"}
            </Link>
          </div>
          {user && (
            <Link to="/mypage" className="me">
              <span className="avatar">{user.nickname.slice(0, 1)}</span>
              <span style={{ minWidth: 0 }}>
                <b style={{ fontSize: 14 }}>{user.nickname}</b>
                <small style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{user.email}</small>
              </span>
            </Link>
          )}
        </nav>
        <main className="content">{children}</main>
      </div>
      <nav className="tabs-bottom" aria-label="아래 메뉴">
        {MENU.map((m) => (
          <NavLink key={m.to} to={m.to} className={({ isActive }) => (isActive ? "active" : "")}>
            <Icon name={m.icon} size={22} />
            {m.short ?? m.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

/** 설문·가입·로그인처럼 가운데 한 칸 화면 */
export function FocusPage({ children, back, right }: { children: ReactNode; back?: string | -1; right?: ReactNode }) {
  const nav = useNavigate();
  return (
    <div className="focus-page">
      <div className="focus-board">
        <div className="focus-top">
          {back !== undefined ? (
            <button className="back" onClick={() => (back === -1 ? nav(-1) : nav(back))}>
              <Icon name="back" size={18} /> 이전
            </button>
          ) : (
            <Link to="/"><Brand size={22} /></Link>
          )}
          {right ?? (back !== undefined && <Brand size={20} />)}
        </div>
        <div className="focus-body">
          <div className="focus-inner">{children}</div>
        </div>
      </div>
    </div>
  );
}

export function Toast({ text, onDone }: { text: string | null; onDone: () => void }) {
  useEffect(() => {
    if (!text) return;
    const t = setTimeout(onDone, 2600);
    return () => clearTimeout(t);
  }, [text, onDone]);
  return text ? <div className="toast" role="status">{text}</div> : null;
}

export function Loading() {
  return (
    <div className="stack" aria-busy="true">
      <div className="skeleton" style={{ minHeight: 64 }} />
      <div className="grid-2">
        <div className="skeleton" style={{ minHeight: 200 }} />
        <div className="skeleton" style={{ minHeight: 200 }} />
      </div>
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card soft stack" role="alert">
      <b>{message}</b>
      {onRetry && <button className="btn sm" onClick={onRetry} style={{ alignSelf: "flex-start" }}>다시 시도</button>}
    </div>
  );
}
