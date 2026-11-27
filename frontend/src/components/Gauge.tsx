import type { RiskLevel } from "../types";
import { LEVEL } from "../format";

/** A2 ClyHealth식 반원 게이지: 0~100, 30·60 경계 눈금 */
export function Gauge({ value, level, label, size = 260 }: { value: number | null; level: RiskLevel; label: string; size?: number }) {
  const r = 100;
  const cx = 120;
  const cy = 120;
  const v = Math.max(0, Math.min(100, value ?? 0));
  const angle = Math.PI * (1 - v / 100);
  const arc = (from: number, to: number) => {
    const a1 = Math.PI * (1 - from / 100);
    const a2 = Math.PI * (1 - to / 100);
    return `M ${cx + r * Math.cos(a1)} ${cy - r * Math.sin(a1)} A ${r} ${r} 0 0 1 ${cx + r * Math.cos(a2)} ${cy - r * Math.sin(a2)}`;
  };
  const tick = (p: number) => {
    const a = Math.PI * (1 - p / 100);
    return { x: cx + (r + 18) * Math.cos(a), y: cy - (r + 18) * Math.sin(a) };
  };
  const diagnosed = level === "DIAGNOSED" || value === null;
  return (
    <figure style={{ margin: 0, display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
      <svg viewBox="0 -14 240 164" width={size} role="img" aria-label={diagnosed ? `${label} 진단됨` : `${label} ${Math.round(v)}%, ${LEVEL[level]}`}>
        <path d={arc(0, 100)} stroke="#E2E0F8" strokeWidth="18" fill="none" strokeLinecap="round" />
        {!diagnosed && v > 0 && <path d={arc(0, v)} stroke="#5652C8" strokeWidth="18" fill="none" strokeLinecap="round" />}
        {!diagnosed && (
          <circle cx={cx + r * Math.cos(angle)} cy={cy - r * Math.sin(angle)} r="11" fill="#fff" stroke="#5652C8" strokeWidth="5" />
        )}
        {[30, 60].map((p) => (
          <text key={p} x={tick(p).x} y={tick(p).y} fontSize="11" fill="#625E80" textAnchor="middle">{p}</text>
        ))}
        <text x="20" y="142" fontSize="11" fill="#625E80" textAnchor="middle">0</text>
        <text x="220" y="142" fontSize="11" fill="#625E80" textAnchor="middle">100</text>
        <text x={cx} y={diagnosed ? 112 : 116} textAnchor="middle" fontSize={diagnosed ? 24 : 44} fontWeight="800" fill="#1F1C3A">
          {diagnosed ? "진단됨" : Math.round(v)}
          {!diagnosed && <tspan fontSize="20" dx="2">%</tspan>}
        </text>
      </svg>
      <figcaption style={{ textAlign: "center" }}>
        <div className="h3">{label}</div>
        <div className="small muted">위험 단계 · <b style={{ color: "#5652C8" }}>{LEVEL[level]}</b></div>
      </figcaption>
    </figure>
  );
}
