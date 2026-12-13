// File kết quả Pipeline (GET /experiments/{name}): kiểm chứng Cổng C bằng GT (F09) + đường công sức–sai sót, oracle box (F10).
import { useExperiment } from "../api/hooks";
import { RISKS, type EffortCurve, type OracleBox, type QcByRisk } from "../api/types";
import { RiskChip } from "../components/domain";
import { Reveal } from "../components/motion";
import { Card, TONE_BG } from "../components/ui";
import { fmtNum } from "../lib/format";

const NoData = () => <p className="t-small text-ink-3">Chưa có số liệu.</p>;

export function ExperimentsSection() {
  const qc = useExperiment("qc_by_risk");
  const effort = useExperiment("effort_curve");
  const oracle = useExperiment("oracle_box");
  return (
    <>
      <h2 className="mt-2 t-title">Kiểm chứng Pipeline</h2>
      <div className="grid grid-cols-3 gap-5">
        <Reveal className="h-full">
          <Card className="h-full" title="mIoU mask AI theo màu" aside={qc.data && <span className="t-small text-ink-3">Model {qc.data.model_version}</span>}>
            {qc.data ? <QcByRiskChart data={qc.data} /> : <NoData />}
          </Card>
        </Reveal>
        <Reveal delay={0.04} className="h-full">
          <Card className="h-full" title="Công sức – sai sót" aside={effort.data && <span className="t-small text-ink-3">gold_report</span>}>
            {effort.data ? <EffortChart data={effort.data} /> : <NoData />}
          </Card>
        </Reveal>
        <Reveal delay={0.08} className="h-full">
          <Card className="h-full" title="Oracle box" aside={oracle.data && <span className="t-small text-ink-3">test vàng</span>}>
            {oracle.data ? <OracleTable data={oracle.data} /> : <NoData />}
          </Card>
        </Reveal>
      </div>
    </>
  );
}

function QcByRiskChart({ data }: { data: QcByRisk }) {
  const ok = data.red.miou < data.yellow.miou && data.yellow.miou < data.green.miou;
  return (
    <>
      <div className="flex h-36 items-end gap-4 border-b border-line px-2">
        {RISKS.map((r) => (
          <div key={r} className="flex flex-1 flex-col items-center gap-1">
            <span className="t-code">{fmtNum(data[r].miou)}</span>
            <span className={`w-full rounded-t ${TONE_BG[r]}`} style={{ height: `${data[r].miou * 110}px` }} />
          </div>
        ))}
      </div>
      <div className="mt-2 flex gap-4 px-2">
        {RISKS.map((r) => (
          <span key={r} className="flex flex-1 flex-col items-center gap-1">
            <RiskChip risk={r} />
            <span className="t-small text-ink-3">{data[r].images} ảnh</span>
          </span>
        ))}
      </div>
      <p className={`mt-3 t-small ${ok ? "text-green-ink" : "text-red-ink"}`}>
        {ok ? "Đỏ < Vàng < Xanh: ảnh Đỏ có mIoU thấp thật." : "Thứ tự Đỏ < Vàng < Xanh chưa đạt – xem lại ngưỡng Cổng C."}
      </p>
    </>
  );
}

const W = 260;
const H = 150;

function EffortChart({ data }: { data: EffortCurve }) {
  const maxLeak = Math.max(...data.rule.map((p) => p.leak_pct), ...data.learned.map((p) => p.leak_pct), 1);
  const path = (pts: EffortCurve["rule"]) =>
    pts.map((p, i) => `${i ? "L" : "M"}${(p.review_pct / 100) * W},${H - (p.leak_pct / maxLeak) * H}`).join(" ");
  return (
    <>
      <svg viewBox={`-4 -4 ${W + 8} ${H + 8}`} className="w-full" role="img" aria-label="Đường công sức – sai sót">
        <path d={`M0,0 V${H} H${W}`} fill="none" stroke="var(--border-strong)" />
        <path d={path(data.rule)} fill="none" stroke="var(--ink-3)" strokeWidth={2} strokeDasharray="5 4" />
        <path d={path(data.learned)} fill="none" stroke="var(--accent)" strokeWidth={2.5} />
      </svg>
      <div className="mt-1 flex justify-between t-caption text-ink-3">
        <span>0% xem</span>
        <span>% object người xem</span>
        <span>100%</span>
      </div>
      <p className="mt-2 flex gap-4 t-small text-ink-2">
        <span className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-accent" />Learned QC</span>
        <span className="flex items-center gap-1.5"><span className="h-0.5 w-4 border-t-2 border-dashed border-ink-3" />Luật</span>
        <span className="text-ink-3">trục dọc: % lỗi lọt</span>
      </p>
    </>
  );
}

function OracleTable({ data }: { data: OracleBox }) {
  return (
    <>
      <div className="mb-3 grid grid-cols-2 gap-3">
        <div>
          <p className="t-small text-ink-2">Pipeline</p>
          <p className="t-stat">{fmtNum(data.pipeline_miou)}</p>
        </div>
        <div>
          <p className="t-small text-ink-2">Box GT → SAM2</p>
          <p className="t-stat text-accent-ink">{fmtNum(data.oracle_miou)}</p>
        </div>
      </div>
      <table className="w-full">
        <tbody>
          {Object.entries(data.per_class).map(([name, v]) => (
            <tr key={name} className="border-t border-line">
              <td className="py-1.5 t-body">{name}</td>
              <td className="text-right t-code text-ink-2">{fmtNum(v.pipeline)}</td>
              <td className="text-right t-code text-accent-ink">{fmtNum(v.oracle)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 t-small text-ink-3">Khoảng cách = phần mIoU mất do detector (box), không phải SAM2.</p>
    </>
  );
}
