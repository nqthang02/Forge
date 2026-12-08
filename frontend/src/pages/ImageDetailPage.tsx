// Chi tiết ảnh (FR-F07): overlay lớn, điểm QC, lý do, bảng object; "Mở trong CVAT ↗" nhánh Pilot / Baseline.
// Rê chuột vào object → khung sáng trên ảnh (vẽ bằng bbox, không sửa mask – sửa trong CVAT).
import { useState } from "react";
import { useParams } from "react-router-dom";
import { useBatch, useImage, useOverlaySrc } from "../api/hooks";
import type { ImageDetail, ImageObject } from "../api/types";
import { OpenCvatButton, RiskChip } from "../components/domain";
import { Page } from "../components/Layout";
import { QueryState } from "../components/StatePanel";
import { Chip, Meter } from "../components/ui";
import { RISK_LABEL, reached } from "../labels";
import { fmtNum } from "../lib/format";

export function ImageDetailPage() {
  const query = useImage(Number(useParams().imageId));
  return <QueryState query={query}>{(image) => <ImageView image={image} />}</QueryState>;
}

/** Object đáng ngờ nhất lên đầu (P(mask sai) cao, rồi SAM thấp). */
const byRisk = (a: ImageObject, b: ImageObject) => (b.p_wrong ?? 1 - b.sam_score) - (a.p_wrong ?? 1 - a.sam_score);

function ImageView({ image }: { image: ImageDetail }) {
  const batch = useBatch(image.batch_id).data;
  const src = useOverlaySrc(`/images/${image.id}/overlay`);
  const [hover, setHover] = useState<number | null>(null);
  const objects = [...image.objects].sort(byRisk);
  const shortName = image.file_name.replace(/\.\w+$/, "");
  const inCvat = batch ? reached(batch.status, "in_cvat") : false;

  return (
    <Page
      crumbs={[
        { label: batch?.name ?? `Batch ${image.batch_id}`, to: `/batches/${image.batch_id}` },
        { label: "Phân loại QC", to: `/review?batch=${image.batch_id}&tab=${image.risk}` },
        { label: shortName },
      ]}
      title={shortName}
      subtitle={`${image.width}×${image.height} · điểm QC ${fmtNum(image.qc_score)} · QC ${image.qc_mode === "learned" ? "học (learned)" : "theo luật"}`}
      actions={
        <>
          <RiskChip risk={image.risk} text={`Luồng ${RISK_LABEL[image.risk]}`} />
          {batch?.baseline && inCvat && <OpenCvatButton imageId={image.id} branch="baseline" label="Mở Baseline" />}
          {inCvat && <OpenCvatButton imageId={image.id} variant="primary" label="Mở trong CVAT" />}
        </>
      }
    >
      <div className="grid grid-cols-[minmax(0,1fr)_340px] items-start gap-5">
        <div className="relative overflow-hidden rounded-xl bg-[#0b0f19]" style={{ aspectRatio: `${image.width} / ${image.height}` }}>
          <img src={src} alt={image.file_name} className="size-full object-contain" />
          <svg className="pointer-events-none absolute inset-0 size-full" viewBox={`0 0 ${image.width} ${image.height}`} preserveAspectRatio="xMidYMid meet">
            {objects
              .filter((o) => o.id === hover)
              .map(({ id, bbox: [x, y, w, h] }) => (
                <rect key={id} x={x} y={y} width={w} height={h} fill="none" stroke="#fff" strokeWidth={4} vectorEffect="non-scaling-stroke" />
              ))}
          </svg>
        </div>

        <section className="flex flex-col rounded-xl border border-line bg-surface p-5">
          <header className="mb-3 flex items-center">
            <h2 className="flex-1 t-h3">Vật thể</h2>
            <span className="rounded-md bg-surface-2 px-2 py-0.5 t-label text-ink-2">{objects.length}</span>
          </header>
          <ul className="flex max-h-[560px] flex-col gap-2 overflow-auto">
            {objects.map((o) => (
              <ObjectRow key={o.id} object={o} onHover={setHover} />
            ))}
          </ul>
          <p className="mt-4 t-small text-ink-3">Sửa mask trong CVAT (tab mới, đúng job + frame của ảnh này). Web không chỉnh mask.</p>
        </section>
      </div>
    </Page>
  );
}

function ObjectRow({ object: o, onHover }: { object: ImageObject; onHover: (id: number | null) => void }) {
  const suspect = o.flag === "suspect";
  return (
    <li
      onMouseEnter={() => onHover(o.id)}
      onMouseLeave={() => onHover(null)}
      className={`flex flex-col gap-1.5 rounded-[10px] border px-3 py-2.5 ${suspect ? "border-red bg-red-soft" : "border-transparent bg-sunken"}`}
    >
      <div className="flex items-center gap-2">
        <span className="flex-1 t-body font-medium">{o.label}</span>
        {o.source === "recovered" && <Chip tone="neutral" dot={false}>khôi phục</Chip>}
        {suspect ? <Chip tone="red">Đáng ngờ</Chip> : <Chip tone="green">Ổn</Chip>}
      </div>
      <div className="flex items-center gap-2">
        <span className="w-9 t-small text-ink-3">SAM</span>
        <Meter tone={o.sam_score >= 0.8 ? "green" : o.sam_score >= 0.6 ? "yellow" : "red"} value={o.sam_score} className="flex-1" />
        <span className="t-code">{fmtNum(o.sam_score)}</span>
      </div>
      <p className="t-small text-ink-2">
        det {fmtNum(o.score)} · IoU box–mask {fmtNum(o.box_mask_iou)} · P(sai) {fmtNum(o.p_wrong)}
      </p>
    </li>
  );
}
