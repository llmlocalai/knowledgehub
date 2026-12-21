// 270-degree gauge. value 0..1, or null when the size is unknown. marker draws a limit.
export function RadialGauge({ value, size = 150, color = "var(--acc2)", label, sub, marker }: {
  value: number | null; size?: number; color?: string; label?: React.ReactNode; sub?: React.ReactNode; marker?: number;
}) {
  const r = size / 2 - 10, c = size / 2, start = Math.PI * 0.75, span = Math.PI * 1.5;
  const at = (a: number, q = r) => `${(c + q * Math.cos(a)).toFixed(2)} ${(c + q * Math.sin(a)).toFixed(2)}`;
  const arc = (v: number) => `M ${at(start)} A ${r} ${r} 0 ${v * span > Math.PI ? 1 : 0} 1 ${at(start + span * v)}`;
  const v = value == null ? 0 : Math.max(0, Math.min(1, value));
  const m = marker == null ? null : start + span * marker;
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="absolute inset-0" aria-hidden="true">
        <path d={arc(1)} fill="none" stroke="var(--track)" strokeWidth={9} strokeDasharray={value == null ? "3 6" : undefined} />
        {v > 0.002 && <path d={arc(v)} fill="none" stroke={color} strokeWidth={9} />}
        {m != null && <path d={`M ${at(m, r - 9)} L ${at(m, r + 9)}`} stroke="var(--acc)" strokeWidth={3} />}
      </svg>
      <div className="relative max-w-[74%] text-center">
        <div className="num">{label}</div>
        {sub && <div className="mt-1 text-xs">{sub}</div>}
      </div>
    </div>
  );
}
