import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import Start from "./pages/Start";
import Concern from "./pages/Concern";
import Survey from "./pages/Survey";
import Signup from "./pages/Signup";
import Login from "./pages/Login";

// 로그인 뒤 화면은 필요할 때 불러온다(첫 화면 로딩을 가볍게)
const Analyzing = lazy(() => import("./pages/Analyzing"));
const Result = lazy(() => import("./pages/Result"));
const ChallengeRec = lazy(() => import("./pages/ChallengeRec"));
const Home = lazy(() => import("./pages/Home"));
const DailyLog = lazy(() => import("./pages/DailyLog"));
const Challenges = lazy(() => import("./pages/Challenges"));
const Report = lazy(() => import("./pages/Report"));
const MyPage = lazy(() => import("./pages/MyPage"));
const Admin = lazy(() => import("./pages/Admin"));

function Private({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  return <>{children}</>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={null}>
          <Routes>
            <Route path="/" element={<Start />} />
            <Route path="/concern" element={<Concern />} />
            <Route path="/survey" element={<Survey kind="INITIAL" />} />
            <Route path="/signup" element={<Signup />} />
            <Route path="/login" element={<Login />} />
            <Route path="/survey/weekly" element={<Private><Survey kind="WEEKLY" /></Private>} />
            <Route path="/loading/:id" element={<Private><Analyzing /></Private>} />
            <Route path="/result" element={<Private><Result /></Private>} />
            <Route path="/result/:id" element={<Private><Result /></Private>} />
            <Route path="/challenges/recommended/:id" element={<Private><ChallengeRec /></Private>} />
            <Route path="/home" element={<Private><Home /></Private>} />
            <Route path="/log" element={<Private><DailyLog /></Private>} />
            <Route path="/challenges" element={<Private><Challenges /></Private>} />
            <Route path="/report" element={<Private><Report /></Private>} />
            <Route path="/mypage" element={<Private><MyPage /></Private>} />
            <Route path="/admin" element={<Private><Admin /></Private>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}
