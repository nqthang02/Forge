// Version model (Figma Trang 7): thẻ điểm v0 → model đang dùng trên test vàng (gold_v0_v1) + danh sách GET /models.
// Chỉ xem: nhận model mới do Pipeline quyết theo thẻ điểm (SRS 4.1), web không có nút triển khai.
import { useExperiment, useModels } from "../api/hooks";
import { useRef } from "react";
import type { GoldModelScore, GoldScorecard, ModelVersion } from "../api/types";
import { Page } from "../components/Layout";
import { Reveal, Stagger } from "../components/motion";
import { Pagination, usePaged } from "../components/Pagination";
import { QueryState } from "../components/StatePanel";
import { Card, Chip, SkeletonCard, SkeletonTable } from "../components/ui";
import { fmtNum } from "../lib/format";

/** Các khóa model trong gold_v0_v1.json (mọi khóa có `miou`). */
function scoredModels(card: GoldScorecard): [string, GoldModelScore][] {
  return Object.entries(card).filter(
    (e): e is [string, GoldModelScore] => typeof e[1] === "object" && e[1] !== null && "miou" in e[1],
  );
}

export function ModelsPage() {
  const gold = useExperiment("gold_v0_v1");
  const models = useModels();
  return (
    <Page
      crumbs={[{ label: "Model" }]}
      title="Version model"
      subtitle="Model mới chỉ được nhận khi tốt hơn trên test vàng (200 ảnh, chỉ chấm – không train, không chỉnh ngưỡng)"
    >
      <QueryState query={gold} skeleton={<SkeletonCard rows={3} label="Đang tải thẻ điểm test vàng…" />}>
        {(card) =>
          card ? (
            <Scorecard card={card} />
          ) : (
            <Card title="Thẻ điểm test vàng">
              <p className="t-small text-ink-3">Chưa có số liệu (gold_v0_v1.json chưa được Pipeline tạo).</p>
            </Card>
          )
        }
      </QueryState>

      <QueryState query={models} skeleton={<SkeletonTable rows={4} cols={5} label="Đang tải danh sách model…" />}>
        {(list) => <ModelTable list={list} />}
      </QueryState>
    </Page>
  );
}

function Scorecard({ card }: { card: GoldScorecard }) {
  const scored = scoredModels(card);
  const base = scored.find(([name]) => name === "v0")?.[1];
  return (
    <Card title="Dòng thời gian trên test vàng" aside={<span className="t-small text-ink-3">{card.split ?? "test vàng"}</span>}>
      <div className="grid gap-5" style={{ gridTemplateColumns: `repeat(${scored.length}, minmax(0, 1fr))` }}>
        {scored.map(([name, s]) => {
          const active = name === card.active;
          return (
            <div key={name} className={`rounded-xl border px-4 py-3.5 ${active ? "border-accent bg-accent-soft" : "border-line bg-sunken"}`}>
              <div className="mb-3 flex items-center">
                <span className="flex-1 t-title">{name}</span>
                {active ? <Chip tone="accent">Đang dùng</Chip> : <Chip>{name === "v0" ? "Gốc" : "Bản trước"}</Chip>}
              </div>
              <dl className="grid grid-cols-3 gap-2">
                <Score label="mIoU" value={s.miou} base={base?.miou} highlight={active} />
                <Score label="Lớp khó" value={s.hard_miou} base={base?.hard_miou} highlight={active} />
                <Score label="SAM oracle" value={s.sam_oracle_miou} base={base?.sam_oracle_miou} highlight={active} />
              </dl>
              {active && (
                <p className="mt-3 t-small text-accent-ink">
                  SAM {card.active_sam ?? "–"} · QC {card.active_qc ?? "–"}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </Card>
  );
}

function Score({ label, value, base, highlight }: { label: string; value?: number; base?: number; highlight: boolean }) {
  const delta = value != null && base != null && highlight ? value - base : null;
  return (
    <div>
      <dt className="t-small text-ink-3">{label}</dt>
      <dd className="t-title">{fmtNum(value ?? null, 3)}</dd>
      {delta != null && delta !== 0 && (
        <dd className={`t-small ${delta > 0 ? "text-green-ink" : "text-red-ink"}`}>
          {delta > 0 ? "+" : "−"}
          {fmtNum(Math.abs(delta), 3)} so với v0
        </dd>
      )}
    </div>
  );
}

function ModelTable({ list }: { list: ModelVersion[] }) {
  const paged = usePaged(list, 8);
  const topRef = useRef<HTMLDivElement>(null);
  return (
    <Reveal>
      <div ref={topRef} className="glass scroll-mt-20 overflow-x-auto rounded-2xl">
        <table className="w-full min-w-[560px]">
          <thead className="border-b border-line bg-sunken text-left t-caption text-ink-3">
            <tr>
              <th className="px-[18px] py-2.5 font-medium">Model</th>
              <th className="px-3 font-medium">Loại</th>
              <th className="px-3 font-medium">Chỉ số</th>
              <th className="w-36 px-[18px] font-medium">Trạng thái</th>
            </tr>
          </thead>
          <Stagger as="tbody">
            {paged.items.map((m) => (
              <tr key={m.name} className="anim-fade-up row-hover border-b border-line last:border-0">
                <td className="px-[18px] py-3 t-code">{m.name}</td>
                <td className="px-3 t-body">
                  {m.kind === "detector"
                    ? (m.name === "v13"
                        ? "Detector (YOLO26-X + SAM2.1-S)"
                        : m.name === "v12"
                          ? "Detector (YOLO26-L + SAM2.1-t)"
                          : "Detector (YOLO-World + SAM2)")
                    : "Model chấm nhãn (QC)"}
                </td>
                <td className="px-3 t-code text-ink-2">
                  {Object.entries(m.metrics)
                    .filter(([, v]) => typeof v !== "object" || v === null)
                    .map(([k, v]) => `${k} ${typeof v === "number" ? fmtNum(v, 3) : String(v)}`)
                    .join(" · ") || "–"}
                </td>
                <td className="px-[18px]">{m.active ? <Chip tone="accent">Đang dùng</Chip> : <Chip>Bản cũ</Chip>}</td>
              </tr>
            ))}
          </Stagger>
        </table>
      </div>
      <Pagination className="mt-3" page={paged.page} pages={paged.pages} total={paged.total} perPage={paged.perPage} onPage={paged.setPage} unit="model" scrollTo={topRef} />
    </Reveal>
  );
}
