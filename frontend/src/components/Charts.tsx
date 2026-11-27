// 차트 라이브러리 없이 SVG로 그린 막대·선 차트 (번들 크기 절약)
export function Bars({ data, height = 180, unit = "", target }: { data: { label: string; value: number; dim?: boolean }[]; height?: number; unit?: string; target?: number }) {
  const max = Math.max(target ?? 0, ...data.map((d) => d.value), 1);
  const w = 100 / data.length;
  return (
    <div style={{ position: "relative" }}>
      <svg viewBox={`0 0 100 ${height / 3}`} preserveAspectRatio="none" style={{ width: "100%", height }} role="img" aria-label={data.map((d) => `${d.label} ${d.value}${unit}`).join(", ")}>
        {target !== undefined && (
          <line x1="0" x2="100" y1={(1 - target / max) * (height / 3 - 2)} y2={(1 - target / max) * (height / 3 - 2)} stroke="#A9A6E4" strokeWidth="0.4" strokeDasharray="1.5 1.5" vectorEffect="non-scaling-stroke" />
        )}
        {data.map((d, i) => {
          const h = (d.value / max) * (height / 3 - 2);
          return <rect key={i} x={i * w + w * 0.22} y={height / 3 - h} width={w * 0.56} height={Math.max(h, 0)} rx="1.4" fill={d.dim ? "#E2E0F8" : "#5652C8"} />;
        })}
      </svg>
      <div style={{ display: "grid", gridTemplateColumns: `repeat(${data.length}, 1fr)`, marginTop: 8 }}>
        {data.map((d, i) => (
          <span key={i} className="tiny muted" style={{ textAlign: "center" }}>{d.label}</span>
        ))}
      </div>
    </div>
  );
}

export function Line({ series, labels, goal, height = 260 }: { series: { name: string; values: (number | null)[]; color: string }[]; labels: string[]; goal?: number; height?: number }) {
  const W = 900;
  const H = height;
  const pad = { l: 48, r: 56, t: 20, b: 36 };
  const lo = 0;
  const hi = 100;
  const x = (i: number) => pad.l + 16 + (labels.length <= 1 ? (W - pad.l - pad.r) / 2 : (i * (W - pad.l - pad.r - 32)) / (labels.length - 1));
  const y = (v: number) => pad.t + (1 - (v - lo) / (hi - lo)) * (H - pad.t - pad.b);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto" }} role="img" aria-label="위험도 추이">
      {[20, 40, 60, 80].map((g) => (
        <g key={g}>
          <line x1={pad.l} x2={W - pad.r} y1={y(g)} y2={y(g)} stroke="#EFEEFC" />
          <text x={pad.l - 10} y={y(g) + 4} fontSize="12" fill="#625E80" textAnchor="end">{g}%</text>
        </g>
      ))}
      {goal !== undefined && (
        <g>
          <line x1={pad.l} x2={W - pad.r} y1={y(goal)} y2={y(goal)} stroke="#A9A6E4" strokeDasharray="6 5" strokeWidth="1.5" />
          <text x={W - pad.r} y={y(goal) - 8} fontSize="13" fill="#5652C8" textAnchor="end">목표 {goal}% 미만</text>
        </g>
      )}
      {series.map((s) => {
        const pts = s.values.map((v, i) => (v === null ? null : [x(i), y(v)] as const)).filter(Boolean) as [number, number][];
        return (
          <g key={s.name}>
            {pts.length > 1 && <polyline points={pts.map((p) => p.join(",")).join(" ")} fill="none" stroke={s.color} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" />}
            {pts.map(([px, py], i) => <circle key={i} cx={px} cy={py} r="6" fill="#fff" stroke={s.color} strokeWidth="3" />)}
          </g>
        );
      })}
      {labels.map((l, i) => (
        <text key={i} x={x(i)} y={H - 10} fontSize="13" fill="#625E80" textAnchor={labels.length > 1 && i === 0 ? "start" : labels.length > 1 && i === labels.length - 1 ? "end" : "middle"}>{l}</text>
      ))}
    </svg>
  );
}
