// 와이어프레임에서 쓴 선 아이콘(stroke 1.8)
const PATHS: Record<string, string> = {
  home: "M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
  flag: "M5 21V4m0 0h11l-2 4 2 4H5",
  chart: "M4 20V10m6 10V4m6 16v-7m4 7H2",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c1.5-4 4.5-6 8-6s6.5 2 8 6",
  plus: "M12 5v14M5 12h14",
  check: "m5 12.5 4.5 4.5L19 7.5",
  chev: "m9 6 6 6-6 6",
  back: "m15 6-6 6 6 6",
  minus: "M5 12h14",
  up: "M7 17 17 7M9 7h8v8",
  down: "M7 7l10 10M17 9v8H9",
  wave: "M4 15c3 0 4-6 8-6s5 6 8 6M4 19h16",
  thumb: "M7 11v9H4v-9zM7 11l4-8a2 2 0 0 1 2 2v4h6a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.8 20H7",
  thumbDown: "M7 13V4H4v9zM7 13l4 8a2 2 0 0 0 2-2v-4h6a2 2 0 0 0 2-2.3l-1.2-7A2 2 0 0 0 17.8 4H7",
  info: "M12 8h.01M11 12h1v5h1M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
  shield: "M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6z",
  fire: "M12 21c-3.9 0-6-2.6-6-6 0-4 3-6 4-10 2 2 3 4 3 6 1-1 1.5-2 1.5-3 2 2 3.5 4.5 3.5 7 0 3.4-2.1 6-6 6z",
};

export function Icon({ name, size = 20, color = "currentColor", width = 1.8 }: { name: string; size?: number; color?: string; width?: number }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" style={{ flex: "none" }}>
      <path d={PATHS[name]} />
    </svg>
  );
}

export function Brand({ size = 26 }: { size?: number }) {
  return (
    <span className="brand" style={{ fontSize: size }}>
      <span className="brand-mark" style={{ width: size + 8, height: size + 8 }}>
        <Icon name="wave" size={size - 6} color="#fff" width={2} />
      </span>
      RUKA
    </span>
  );
}
