// Chi tiết ảnh (FR-F07, UX-08, UX-10): overlay lớn, thanh QC có vạch ngưỡng, khối AI vs nhãn cuối, InfoTip.
import { useState } from "react";
import { useParams } from "react-router-dom";
import * as m from "motion/react-m";
import { useBatch, useBatchGates, useImage, useOverlaySrc } from "../api/hooks";
import type { ImageAiFinal, ImageDetail, ImageObject, Risk } from "../api/types";
import { MissingImage, OpenCvatButton, RiskChip } from "../components/domain";
import { InfoTip } from "../components/InfoTip";
import { Page } from "../components/Layout";
import { Reveal } from "../components/motion";
import { Pagination, usePaged } from "../components/Pagination";
import { QueryState } from "../components/StatePanel";
import { Card, Chip, Meter, Skeleton, SkeletonPage } from "../components/ui";
import { RISK_LABEL, reached } from "../labels";
import { fmtNum } from "../lib/format";
import { DUR, EASE_OUT } from "../lib/motion";

export function ImageDetailPage() {
  const query = useImage(Number(useParams().imageId));
  return <QueryState query={query} skeleton={<SkeletonPage />}>{(image) => <ImageView key={image.id} image={image} />}</QueryState>;
}

/** Object đáng ngờ nhất lên đầu (P(mask sai) cao, rồi SAM thấp). */
const byRisk = (a: ImageObject, b: ImageObject) => (b.p_wrong ?? 1 - b.sam_score) - (a.p_wrong ?? 1 - a.sam_score);

function ImageView({ image }: { image: ImageDetail }) {
  const batch = useBatch(image.batch_id).data;
  const gates = useBatchGates(image.batch_id, batch?.status).data?.gates;
  const redBelow = gates?.C.thresholds.red_below;
  const greenFrom = gates?.C.thresholds.green_from;

  const src = useOverlaySrc(`/images/${image.id}/overlay`);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const objects = [...image.objects].sort(byRisk);
  const objPaged = usePaged(objects, 10);
  const shortName = image.file_name.replace(/\.\w+$/, "");
  const inCvat = batch ? reached(batch.status, "in_cvat") : false;

  return (
    <Page
      crumbs={[
        { label: batch?.name ?? `Batch ${image.batch_id}`, to: `/batches/${image.batch_id}` },
        { label: "Phân loại (Cổng C)", to: `/review?batch=${image.batch_id}&tab=${image.risk}` },
        { label: shortName },
      ]}
      title={shortName}
      helpAnchor="cong-c"
      subtitle={`${image.width}×${image.height} · điểm QC ${fmtNum(image.qc_score)} · QC ${image.qc_mode === "learned" ? "học (learned)" : "theo luật"}`}
      actions={
        <>
          <RiskChip risk={image.risk} text={`Luồng ${RISK_LABEL[image.risk]}`} />
          {batch?.baseline && inCvat && <OpenCvatButton imageId={image.id} branch="baseline" label="Mở Baseline" />}
          {inCvat && <OpenCvatButton imageId={image.id} variant="primary" label="Mở trong CVAT" />}
        </>
      }
    >
      {/* Thanh điểm QC có vạch ngưỡng (UX-08) */}
      <Card>
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1 t-label text-ink">
            Điểm QC ảnh <InfoTip term="qc_score" />
          </span>
          <Meter tone={image.risk} value={image.qc_score} redBelow={redBelow} greenFrom={greenFrom} className="flex-1" />
          <span className="t-code font-medium">{fmtNum(image.qc_score)}</span>
        </div>
        <p className="mt-2 t-small text-ink-2">
          Điểm QC ảnh = 1 − trung bình P(sai) của các object trong ảnh · thấp = nghi sai
          {redBelow !== undefined && greenFrom !== undefined && (
            <> · &lt; {redBelow.toFixed(2)} → Đỏ, ≥ {greenFrom.toFixed(2)} → Xanh</>
          )}
          .
        </p>
      </Card>

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="relative overflow-hidden rounded-xl bg-toast" style={{ aspectRatio: `${image.width} / ${image.height}` }}>
          {!loaded && !failed && <Skeleton className="absolute inset-0 rounded-none" />}
          {failed && <MissingImage />}
          <m.img
            src={src}
            alt={image.file_name}
            width={image.width}
            height={image.height}
            loading="lazy"
            decoding="async"
            onLoad={() => setLoaded(true)}
            onError={() => setFailed(true)}
            initial={{ opacity: 0 }}
            animate={{ opacity: loaded ? 1 : 0 }}
            transition={{ duration: DUR.slow, ease: EASE_OUT }}
            className="size-full object-contain"
          />
          <svg className="pointer-events-none absolute inset-0 size-full text-white" viewBox={`0 0 ${image.width} ${image.height}`} preserveAspectRatio="xMidYMid meet">
            {objects
              .filter((o) => o.id === hover)
              .map(({ id, bbox: [x, y, w, h] }) => (
                <rect key={id} x={x} y={y} width={w} height={h} fill="none" stroke="currentColor" strokeWidth={4} vectorEffect="non-scaling-stroke" />
              ))}
          </svg>
        </div>

        <div className="flex flex-col gap-5">
          <section className="flex flex-col glass rounded-2xl p-5">
            <header className="mb-3 flex items-center">
              <h2 className="flex-1 t-h3">Vật thể</h2>
              <span className="rounded-md bg-surface-2 px-2 py-0.5 t-label text-ink-2">{objects.length}</span>
            </header>
            <ul className="flex flex-col gap-2">
              {objPaged.items.map((o) => (
                <ObjectRow key={o.id} object={o} onHover={setHover} />
              ))}
            </ul>
            <Pagination className="mt-3" page={objPaged.page} pages={objPaged.pages} total={objPaged.total} perPage={objPaged.perPage} onPage={objPaged.setPage} unit="vật thể" />
            <p className="mt-4 t-small text-ink-3">Sửa mask trong CVAT (tab mới, đúng job + frame của ảnh này). Web không chỉnh mask.</p>
          </section>

          {image.ai_vs_final && (
            <Reveal>
              <AiVsFinalCard risk={image.risk} data={image.ai_vs_final} />
            </Reveal>
          )}
        </div>
      </div>
    </Page>
  );
}

function AiVsFinalCard({ risk, data }: { risk: Risk; data: ImageAiFinal }) {
  const verdict =
    risk === "red" && data.changed
      ? { cls: "bg-green-soft text-green-ink", text: "Cổng C đoán đúng: ảnh này cần sửa." }
      : risk === "green" && data.changed
        ? { cls: "bg-yellow-soft text-yellow-ink", text: "Cổng C bỏ sót: ảnh Xanh nhưng phải sửa." }
        : risk === "green" && !data.changed
          ? { cls: "bg-green-soft text-green-ink", text: "Cổng C đoán đúng: tự nhận được." }
          : { cls: "bg-sunken text-ink-2", text: data.changed ? "Ảnh đã được chỉnh sửa khi duyệt." : "Giữ nguyên toàn bộ mask AI." };

  return (
    <Card title="AI vs nhãn cuối">
      <div className="grid grid-cols-4 gap-2 text-center">
        {[
          { label: "Giữ", val: data.kept },
          { label: "Sửa", val: data.edited },
          { label: "Xóa", val: data.deleted },
          { label: "Thêm", val: data.added },
        ].map((c) => (
          <div key={c.label} className="rounded-lg border border-line bg-sunken px-2 py-2">
            <p className="t-caption text-ink-3">{c.label}</p>
            <p className="t-h3 text-ink">{c.val}</p>
          </div>
        ))}
      </div>
      <p className={`mt-3 rounded-lg px-3 py-2 t-label ${verdict.cls}`}>{verdict.text}</p>
    </Card>
  );
}

function ObjectRow({ object: o, onHover }: { object: ImageObject; onHover: (id: number | null) => void }) {
  const suspect = o.flag === "suspect";
  return (
    <li
      onMouseEnter={() => onHover(o.id)}
      onMouseLeave={() => onHover(null)}
      className={`flex flex-col gap-1.5 rounded-md border px-3 py-2.5 transition-colors duration-150 ${
        suspect ? "border-red bg-red-soft" : "border-transparent bg-sunken hover:border-line-strong"
      }`}
    >
      <div className="flex items-center gap-2">
        <span className="flex-1 t-body font-medium">{o.label}</span>
        {o.source === "recovered" && (
          <span className="inline-flex items-center gap-1">
            <Chip tone="neutral" dot={false}>khôi phục</Chip>
            <InfoTip term="recovered" />
          </span>
        )}
        {suspect ? <Chip tone="red">Đáng ngờ</Chip> : <Chip tone="green">Ổn</Chip>}
      </div>
      <div className="flex items-center gap-2">
        <span className="inline-flex w-12 items-center gap-1 t-small text-ink-3">
          SAM <InfoTip term="sam" />
        </span>
        <Meter tone={o.sam_score >= 0.8 ? "green" : o.sam_score >= 0.6 ? "yellow" : "red"} value={o.sam_score} className="flex-1" />
        <span className="t-code">{fmtNum(o.sam_score)}</span>
      </div>
      <p className="flex flex-wrap items-center gap-x-1.5 t-small text-ink-2">
        <span className="inline-flex items-center gap-1">
          det <InfoTip term="det" /> {fmtNum(o.score)}
        </span>
        <span>·</span>
        <span className="inline-flex items-center gap-1">
          IoU box–mask <InfoTip term="box_mask_iou" /> {fmtNum(o.box_mask_iou)}
        </span>
        <span>·</span>
        <span className="inline-flex items-center gap-1">
          P(sai) <InfoTip term="p_wrong" /> {fmtNum(o.p_wrong)}
        </span>
      </p>
    </li>
  );
}
