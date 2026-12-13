// Trang Model (chỉ xem): bộ model đang dùng, tiến bộ qua các phiên bản trên test vàng, lịch sử phiên bản.
// Người dùng không chọn model: nhóm AI huấn luyện và chỉ nhận bản mới khi tốt hơn trên test vàng (SRS 4.1).
import { useRef } from "react";
import { useExperiment, useModels } from "../api/hooks";
import type { GoldModelScore, GoldScorecard, ModelVersion } from "../api/types";
import { Icon } from "../components/Icon";
import { Page } from "../components/Layout";
import { Reveal, Stagger } from "../components/motion";
import { Pagination, usePaged } from "../components/Pagination";
import { QueryState } from "../components/StatePanel";
import { Card, Chip, SkeletonCard, SkeletonTable } from "../components/ui";
import { fmtDate, fmtInt, fmtNum } from "../lib/format";
import { detectorParts, detectorTech, qcLabel, readableMetrics } from "../lib/models";

/** Các model có điểm trên test vàng (khóa có `miou`), sắp theo số phiên bản. */
function scoredModels(card: GoldScorecard): [string, GoldModelScore & Record<string, unknown>][] {
  return Object.entries(card)
    .filter((e): e is [string, GoldModelScore & Record<string, unknown>] => typeof e[1] === "object" && e[1] !== null && "miou" in e[1])
    .sort((a, b) => Number(a[0].slice(1)) - Number(b[0].slice(1)));
}

export function ModelsPage() {
  const gold = useExperiment("gold_v0_v1");
  const models = useModels();
  return (
    <Page crumbs={[{ label: "Model" }]} title="Model AI" subtitle="Bộ model hệ thống đang dùng để vẽ mask và chấm rủi ro">
      <div className="flex items-start gap-3 rounded-2xl border border-line bg-sunken px-4 py-3">
        <Icon name="lock" size={18} className="mt-0.5 shrink-0 text-ink-3" />
        <p className="t-small text-ink-2">
          Bạn không cần chọn model. Nhóm AI huấn luyện phiên bản mới, và hệ thống chỉ chuyển sang dùng khi phiên bản đó chấm{" "}
          <b className="text-ink">tốt hơn</b> trên bộ test vàng 200 ảnh cố định (bộ này chỉ dùng để chấm, không dùng để huấn luyện).
        </p>
      </div>

      <QueryState query={gold} skeleton={<SkeletonCard rows={3} label="Đang tải kết quả chấm…" />}>
        {(card) =>
          card ? (
            <>
              <ActiveCard
                card={card}
                detector={models.data?.find((m) => m.kind === "detector" && m.active)?.name ?? card.active}
                qc={models.data ? models.data.find((m) => m.kind === "qc" && m.active) : undefined}
              />
              <Progress card={card} active={models.data?.find((m) => m.kind === "detector" && m.active)?.name ?? card.active} />
            </>
          ) : (
            <Card title="Bộ model đang dùng">
              <p className="t-small text-ink-3">Chưa có kết quả chấm trên test vàng. Nhóm AI sẽ cập nhật sau khi chấm xong.</p>
            </Card>
          )
        }
      </QueryState>

      <QueryState query={models} skeleton={<SkeletonTable rows={4} cols={4} label="Đang tải lịch sử phiên bản…" />}>
        {(list) => <History list={list} />}
      </QueryState>
    </Page>
  );
}

function ActiveCard({ card, detector, qc }: { card: GoldScorecard; detector: string; qc?: ModelVersion }) {
  const scored = scoredModels(card);
  const cur = scored.find(([n]) => n === detector)?.[1];
  const base = scored.find(([n]) => n === "v0")?.[1];
  const parts = detectorParts(detector);
  const auc = typeof qc?.metrics.auc_cv === "number" ? qc.metrics.auc_cv : undefined;
  const fallback = detector !== card.active;
  const steps = [
    { no: 1, title: "Tìm vật thể", tech: parts.detector, desc: "Khoanh hộp quanh xe, người, xe máy… trong ảnh" },
    { no: 2, title: "Vẽ mask", tech: parts.segmenter, desc: "Tô chính xác đường viền từng vật thể" },
    { no: 3, title: "Chấm rủi ro", tech: qcLabel(qc ? qc.name : fallback ? null : card.active_qc), desc: "Đoán mask nào dễ sai để xếp ảnh Đỏ / Vàng / Xanh" },
  ];
  return (
    <Card
      title={
        <span className="flex items-center gap-2">
          Bộ model đang dùng <Chip tone="accent">Model {detector}</Chip>
        </span>
      }
      aside={card.generated_at ? <span className="t-small text-ink-3">Chấm ngày {fmtDate(card.generated_at)}</span> : undefined}
    >
      {fallback && (
        <p className="mb-3 rounded-lg bg-yellow-soft px-3 py-2 t-small text-yellow-ink">
          Bản tốt nhất là Model {card.active}, nhưng máy chủ này chưa có đủ file model đó nên đang chạy Model {detector}.
        </p>
      )}
      <ol className="grid gap-3 md:grid-cols-3">
        {steps.map((s) => (
          <li key={s.no} className="rounded-xl border border-line bg-sunken px-4 py-3.5">
            <div className="flex items-center gap-2 t-small text-ink-3">
              <span className="grid size-5 place-items-center rounded-full bg-accent-soft t-label text-accent-ink">{s.no}</span>
              {s.title}
            </div>
            <p className="mt-1.5 t-body font-semibold">{s.tech}</p>
            <p className="mt-1 t-small text-ink-2">{s.desc}</p>
          </li>
        ))}
      </ol>
      {cur && (
        <dl className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Độ chính xác mask" value={fmtNum(cur.miou, 2)} note={base && detector !== "v0" ? `v0 chỉ đạt ${fmtNum(base.miou, 2)}` : undefined} good />
          {typeof cur.vn_miou === "number" && <Stat label="Trên ảnh Việt Nam" value={fmtNum(cur.vn_miou, 2)} note="150 ảnh nhóm tự gán" />}
          {typeof cur.hard_miou === "number" && (
            <Stat label="Loại khó (xe đạp, người lái…)" value={fmtNum(cur.hard_miou, 2)} note={base?.hard_miou != null && detector !== "v0" ? `v0 chỉ đạt ${fmtNum(base.hard_miou, 2)}` : undefined} />
          )}
          {auc != null && <Stat label="Độ tin cậy chấm rủi ro" value={fmtNum(auc, 2)} note="AUC, tối đa 1" />}
        </dl>
      )}
      <p className="mt-3 t-small text-ink-3">Các điểm là mIoU (mức trùng khớp giữa mask AI và mask chuẩn), từ 0 đến 1, càng cao càng tốt.</p>
    </Card>
  );
}

function Stat({ label, value, note, good }: { label: string; value: string; note?: string; good?: boolean }) {
  return (
    <div className="rounded-xl bg-sunken px-3.5 py-3">
      <dt className="t-small text-ink-3">{label}</dt>
      <dd className={`t-stat ${good ? "text-accent-ink" : ""}`}>{value}</dd>
      {note && <dd className="t-small text-ink-3">{note}</dd>}
    </div>
  );
}

function Progress({ card, active: activeName }: { card: GoldScorecard; active: string }) {
  const scored = scoredModels(card);
  if (scored.length < 2) return null;
  const max = Math.max(...scored.map(([, s]) => s.miou));
  return (
    <Card title="Tiến bộ qua các phiên bản" aside={<span className="t-small text-ink-3">Độ chính xác mask trên test vàng</span>}>
      <ul className="space-y-2.5">
        {scored.map(([name, s]) => {
          const active = name === activeName;
          return (
            <li key={name} className="grid grid-cols-[96px_1fr_48px] items-center gap-3 md:grid-cols-[96px_160px_1fr_48px]">
              <span className={`whitespace-nowrap t-body font-medium ${active ? "text-accent-ink" : ""}`}>Model {name}</span>
              <span className="hidden t-small text-ink-3 md:block">{detectorTech(name)}</span>
              <span className="h-2.5 overflow-hidden rounded-full bg-sunken">
                <span
                  className={`block h-full rounded-full transition-[width] duration-500 ${active ? "bg-accent" : "bg-ink-3/40"}`}
                  style={{ width: `${(s.miou / max) * 100}%` }}
                />
              </span>
              <span className={`text-right t-body font-medium tabular-nums ${active ? "text-accent-ink" : "text-ink-2"}`}>{fmtNum(s.miou, 2)}</span>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

function History({ list }: { list: ModelVersion[] }) {
  // Đang dùng lên đầu, sau đó phiên bản mới trước.
  const sorted = [...list].sort((a, b) => Number(b.active) - Number(a.active) || Number(b.name.replace(/\D/g, "")) - Number(a.name.replace(/\D/g, "")));
  const paged = usePaged(sorted, 8);
  const topRef = useRef<HTMLDivElement>(null);
  return (
    <Reveal>
      <h2 className="mb-2 t-h3">Lịch sử phiên bản</h2>
      <div ref={topRef} className="glass scroll-mt-20 overflow-x-auto rounded-2xl">
        <table className="w-full min-w-[620px]">
          <thead className="border-b border-line bg-sunken text-left t-caption text-ink-3">
            <tr>
              <th className="px-[18px] py-2.5 font-medium">Phiên bản</th>
              <th className="px-3 font-medium">Vai trò · công nghệ</th>
              <th className="px-3 font-medium">Kết quả</th>
              <th className="w-32 px-[18px] font-medium">Trạng thái</th>
            </tr>
          </thead>
          <Stagger as="tbody">
            {paged.items.map((m) => {
              const shown = readableMetrics(m.metrics).slice(0, 2);
              return (
                <tr key={`${m.kind}-${m.name}`} className="anim-fade-up row-hover border-b border-line last:border-0">
                  <td className="px-[18px] py-3 t-body font-medium">{m.kind === "qc" ? qcLabel(m.name) : `Model ${m.name}`}</td>
                  <td className="px-3 t-small">
                    {m.kind === "detector" ? (
                      <>
                        Vẽ mask <span className="text-ink-3">· {detectorParts(m.name).detector} + {detectorParts(m.name).segmenter}</span>
                      </>
                    ) : (
                      <>
                        Chấm rủi ro <span className="text-ink-3">· xếp ảnh Đỏ / Vàng / Xanh</span>
                      </>
                    )}
                  </td>
                  <td className="px-3 t-small text-ink-2">
                    {shown.length ? (
                      shown.map((x) => (
                        <span key={x.key} title={x.hint} className="mr-3 inline-block whitespace-nowrap">
                          {x.label}: <b className="text-ink">{x.kind === "count" ? fmtInt(x.value) : fmtNum(x.value, 2)}</b>
                        </span>
                      ))
                    ) : (
                      <span className="text-ink-3">Chưa chấm trên test vàng</span>
                    )}
                  </td>
                  <td className="px-[18px]">{m.active ? <Chip tone="accent">Đang dùng</Chip> : <Chip>Bản cũ</Chip>}</td>
                </tr>
              );
            })}
          </Stagger>
        </table>
      </div>
      <Pagination className="mt-3" page={paged.page} pages={paged.pages} total={paged.total} perPage={paged.perPage} onPage={paged.setPage} unit="phiên bản" scrollTo={topRef} />
    </Reveal>
  );
}
