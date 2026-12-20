import { cn } from "@/lib/utils";

/** A deterministic, palette-driven cover for a project (no fake screenshots). */
export function ProjectCover({
  palette,
  title,
  className,
  aspect = "16:9",
}: {
  palette?: Record<string, string>;
  title?: string;
  className?: string;
  aspect?: string;
}) {
  const p = palette || {};
  const bg1 = p.bg1 || "#1b1035";
  const bg2 = p.bg2 || "#3d1d63";
  const accent = p.accent || "#b18cff";
  const accent2 = p.accent2 || "#4fe3d0";
  const ink = p.ink || "#f6f1ff";
  const initials = (title || "Untitled")
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join("");
  return (
    <div
      className={cn("relative overflow-hidden rounded-xl", className)}
      style={{ background: `linear-gradient(135deg, ${bg1}, ${bg2})`, aspectRatio: aspect.replace(":", "/") }}
    >
      <svg viewBox="0 0 320 180" className="absolute inset-0 h-full w-full" preserveAspectRatio="xMidYMid slice" aria-hidden>
        <circle cx="250" cy="42" r="58" fill={accent} opacity="0.22" />
        <circle cx="250" cy="42" r="34" fill="none" stroke={accent} strokeOpacity="0.5" />
        <circle cx="68" cy="128" r="44" fill={accent2} opacity="0.12" />
        <path d="M-10 150 Q 80 118 160 148 T 340 138" fill="none" stroke={accent2} strokeOpacity="0.35" strokeWidth="1.5" />
        <path d="M-10 164 Q 90 132 170 160 T 340 152" fill="none" stroke={accent2} strokeOpacity="0.16" strokeWidth="1" />
        {[24, 60, 96, 132, 168, 204, 240, 276].map((x, i) => (
          <circle key={x} cx={x} cy={22 + ((i * 37) % 60)} r={i % 3 === 0 ? 1.8 : 1} fill={ink} opacity={0.2 + (i % 4) * 0.07} />
        ))}
        <rect x="20" y="20" width="74" height="22" rx="11" fill={accent} opacity="0.18" />
      </svg>
      <div className="absolute inset-0 flex items-end justify-between p-3.5">
        <span className="font-display text-[26px] leading-none opacity-90" style={{ color: ink }}>
          {initials}
        </span>
        <span className="rounded-full border border-white/10 bg-black/25 px-2 py-0.5 text-[10px] tracking-wide text-white/70 backdrop-blur">
          {aspect}
        </span>
      </div>
    </div>
  );
}
