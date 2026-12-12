// Hình vẽ đơn giản cho từng bước của trang Hướng dẫn: vẽ bằng SVG + màu token (tự theo theme sáng/tối),
// không dùng ảnh chụp màn hình nên không phải cập nhật khi giao diện đổi.
import type { ReactNode } from "react";
import type { StepKey } from "../../guide";

const FRAME = "fill-surface-2 stroke-line-strong";
const SOFT = "fill-surface stroke-line";
const RISK_STROKE = { red: "fill-surface stroke-red", yellow: "fill-surface stroke-yellow", green: "fill-surface stroke-green" } as const;
const RISK_FILL = { red: "fill-red", yellow: "fill-yellow", green: "fill-green" } as const;

function Photo({ x, y, w, h }: { x: number; y: number; w: number; h: number }) {
  // Một "ảnh đường phố": trời + mặt đường + vạch kẻ.
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx={6} className={SOFT} strokeWidth={1.5} />
      <path d={`M${x} ${y + h * 0.62} L${x + w} ${y + h * 0.62} L${x + w} ${y + h - 6} Q${x + w} ${y + h} ${x + w - 6} ${y + h} L${x + 6} ${y + h} Q${x} ${y + h} ${x} ${y + h - 6} Z`} className="fill-ink-3/25" />
      <path d={`M${x + w / 2} ${y + h * 0.66} L${x + w / 2} ${y + h * 0.95}`} className="stroke-surface" strokeWidth={2} strokeDasharray="4 4" />
    </g>
  );
}

function Gate({ x, y, id }: { x: number; y: number; id: string }) {
  return (
    <g>
      <rect x={x - 11} y={y - 11} width={22} height={22} rx={4} transform={`rotate(45 ${x} ${y})`} className="fill-accent stroke-surface" strokeWidth={2} />
      <text x={x} y={y + 4} textAnchor="middle" fontSize={11} className="fill-on-accent font-bold">{id}</text>
    </g>
  );
}

const ART: Record<StepKey, ReactNode> = {
  prepare: (
    <>
      <rect x={30} y={22} width={130} height={96} rx={10} className={FRAME} strokeWidth={1.5} />
      <circle cx={44} cy={34} r={3} className="fill-red" />
      <circle cx={54} cy={34} r={3} className="fill-yellow" />
      <circle cx={64} cy={34} r={3} className="fill-green" />
      <path d="M44 100 L66 84 L86 90 L108 66 L130 70 L146 52" className="fill-none stroke-accent" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
      <path d="M44 106 L146 106" className="stroke-line-strong" strokeWidth={1.5} />
      <rect x={160} y={52} width={52} height={52} rx={10} className="fill-brand-2/20 stroke-brand-2" strokeWidth={2} />
      <rect x={172} y={64} width={28} height={28} rx={5} className="fill-brand-2/40" />
      {[0, 1, 2].map((i) => (
        <g key={i}>
          <path d={`M${174 + i * 12} 52 L${174 + i * 12} 44`} className="stroke-brand-2" strokeWidth={2} />
          <path d={`M${174 + i * 12} 104 L${174 + i * 12} 112`} className="stroke-brand-2" strokeWidth={2} />
        </g>
      ))}
    </>
  ),
  validate: (
    <>
      {[0, 1, 2].map((c) =>
        [0, 1].map((r) => {
          const x = 24 + c * 58;
          const y = 20 + r * 54;
          const bad = (c === 1 && r === 0) || (c === 2 && r === 1);
          return (
            <g key={`${c}-${r}`} opacity={bad ? 0.55 : 1}>
              <Photo x={x} y={y} w={50} h={44} />
              <circle cx={x + 44} cy={y + 6} r={8} className={bad ? "fill-red" : "fill-green"} />
              <path
                d={bad ? `M${x + 40.5} ${y + 2.5} L${x + 47.5} ${y + 9.5} M${x + 47.5} ${y + 2.5} L${x + 40.5} ${y + 9.5}` : `M${x + 40} ${y + 6} L${x + 43} ${y + 9} L${x + 48} ${y + 3}`}
                className="fill-none stroke-surface"
                strokeWidth={2}
                strokeLinecap="round"
              />
            </g>
          );
        }),
      )}
      <Gate x={214} y={70} id="A" />
    </>
  ),
  run: (
    <>
      <Photo x={22} y={18} w={150} h={104} />
      <rect x={36} y={66} width={40} height={30} rx={3} className="fill-red/35 stroke-red" strokeWidth={2} />
      <rect x={88} y={60} width={32} height={26} rx={3} className="fill-yellow/35 stroke-yellow" strokeWidth={2} />
      <rect x={130} y={70} width={30} height={22} rx={3} className="fill-green/35 stroke-green" strokeWidth={2} />
      <Gate x={196} y={36} id="B" />
      <Gate x={196} y={78} id="C" />
      <g>
        <rect x={184} y={100} width={8} height={18} rx={2} className="fill-red" />
        <rect x={194} y={106} width={8} height={12} rx={2} className="fill-yellow" />
        <rect x={204} y={96} width={8} height={22} rx={2} className="fill-green" />
      </g>
    </>
  ),
  push: (
    <>
      {(["red", "yellow", "green"] as const).map((c, i) => (
        <g key={c}>
          <rect x={22 + i * 10} y={30 + i * 22} width={92} height={34} rx={8} className={RISK_STROKE[c]} strokeWidth={2} />
          <rect x={32 + i * 10} y={42 + i * 22} width={10} height={10} rx={2} className={RISK_FILL[c]} />
          <rect x={48 + i * 10} y={44 + i * 22} width={48} height={6} rx={3} className="fill-ink-3/40" />
        </g>
      ))}
      <path d="M134 70 L166 70" className="stroke-accent" strokeWidth={3} strokeLinecap="round" />
      <path d="M158 62 L168 70 L158 78" className="fill-none stroke-accent" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
      <rect x={176} y={40} width={50} height={60} rx={10} className="fill-accent-soft stroke-accent" strokeWidth={2} />
      <text x={201} y={75} textAnchor="middle" fontSize={12} className="fill-accent-ink font-bold">CVAT</text>
    </>
  ),
  review: (
    <>
      <Photo x={22} y={18} w={150} h={104} />
      <path d="M50 96 L60 66 L96 60 L112 74 L106 100 Z" className="fill-red/25 stroke-red" strokeWidth={2} strokeLinejoin="round" />
      {[
        [50, 96],
        [60, 66],
        [96, 60],
        [112, 74],
        [106, 100],
      ].map(([x, y]) => (
        <circle key={`${x}-${y}`} cx={x} cy={y} r={3.5} className="fill-surface stroke-red" strokeWidth={2} />
      ))}
      <path d="M112 74 L128 86 L121 88 L126 98 L122 100 L117 90 L112 95 Z" className="fill-ink stroke-surface" strokeWidth={1.2} strokeLinejoin="round" />
      <Gate x={204} y={44} id="D" />
      <circle cx={204} cy={96} r={16} className="fill-green-soft stroke-green" strokeWidth={2} />
      <path d="M196 96 L202 102 L212 90" className="fill-none stroke-green" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
    </>
  ),
  pull: (
    <>
      <rect x={24} y={30} width={60} height={70} rx={10} className="fill-accent-soft stroke-accent" strokeWidth={2} />
      <text x={54} y={70} textAnchor="middle" fontSize={12} className="fill-accent-ink font-bold">CVAT</text>
      <path d="M96 65 L134 65" className="stroke-accent" strokeWidth={3} strokeLinecap="round" />
      <path d="M126 57 L136 65 L126 73" className="fill-none stroke-accent" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
      {["COCO", "LOG"].map((t, i) => (
        <g key={t}>
          <path d={`M${150 + i * 40} ${26 + i * 16} h26 l10 10 v50 h-36 Z`} className="fill-surface stroke-line-strong" strokeWidth={1.5} strokeLinejoin="round" />
          <text x={168 + i * 40} y={64 + i * 16} textAnchor="middle" fontSize={9} className="fill-ink-2 font-bold">{t}</text>
          <rect x={156 + i * 40} y={72 + i * 16} width={24} height={4} rx={2} className="fill-ink-3/40" />
        </g>
      ))}
    </>
  ),
  measure: (
    <>
      <rect x={22} y={18} width={196} height={104} rx={10} className={FRAME} strokeWidth={1.5} />
      <path d="M40 104 L200 104" className="stroke-line-strong" strokeWidth={1.5} />
      {[
        [52, 58, "fill-ink-3/50"],
        [76, 30, "fill-brand-1"],
        [112, 50, "fill-ink-3/50"],
        [136, 26, "fill-brand-2"],
      ].map(([x, h, cls]) => (
        <rect key={String(x)} x={Number(x)} y={104 - Number(h)} width={18} height={Number(h)} rx={3} className={String(cls)} />
      ))}
      <circle cx={186} cy={58} r={20} className="fill-none stroke-line" strokeWidth={6} />
      <path d="M186 38 A20 20 0 1 1 168 66" className="fill-none stroke-green" strokeWidth={6} strokeLinecap="round" />
      <text x={186} y={62} textAnchor="middle" fontSize={10} className="fill-ink font-bold">IoU</text>
    </>
  ),
  retrain: (
    <>
      <path d="M70 40 A46 46 0 0 1 150 40" className="fill-none stroke-accent" strokeWidth={3} strokeLinecap="round" />
      <path d="M142 30 L152 42 L138 46" className="fill-none stroke-accent" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
      <path d="M150 100 A46 46 0 0 1 70 100" className="fill-none stroke-brand-2" strokeWidth={3} strokeLinecap="round" />
      <path d="M78 110 L68 98 L82 94" className="fill-none stroke-brand-2" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" />
      <rect x={22} y={52} width={56} height={36} rx={8} className="fill-surface stroke-line-strong" strokeWidth={1.5} />
      <text x={50} y={74} textAnchor="middle" fontSize={11} className="fill-ink-2 font-bold">Nhãn</text>
      <rect x={142} y={50} width={76} height={40} rx={10} className="fill-brand-2/20 stroke-brand-2" strokeWidth={2} />
      <text x={180} y={75} textAnchor="middle" fontSize={11} className="fill-ink font-bold">Model v+1</text>
    </>
  ),
};

export function StepArt({ step, className = "" }: { step: StepKey; className?: string }) {
  return (
    <svg viewBox="0 0 240 140" role="img" aria-label="Hình minh hoạ bước" className={`h-auto w-full ${className}`}>
      {ART[step]}
    </svg>
  );
}
