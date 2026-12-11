// Cài đặt: Kết nối CVAT của người dùng (FR-F13) + ngưỡng Cổng C và tỉ lệ mẫu duyệt (chỉ xem – Pipeline chốt từ seed).
import { useState, type FormEvent } from "react";
import { useConnectCvat, useDisconnectCvat, useExperiment, useHealth, useMe } from "../api/hooks";
import { RISKS, type CvatStatus } from "../api/types";
import { RiskChip } from "../components/domain";
import { Icon } from "../components/Icon";
import { Page } from "../components/Layout";
import { useErrorToast, useToast } from "../components/Toast";
import { Button, Card, Field, FormError, inputClass } from "../components/ui";
import { REVIEW_SAMPLE_PCT } from "../labels";
import { fmtDateTime, fmtNum } from "../lib/format";

export function SettingsPage() {
  const cvat = useMe().data?.cvat;
  return (
    <Page crumbs={[{ label: "Cài đặt" }]} title="Cài đặt" subtitle="Kết nối CVAT của bạn, ngưỡng Cổng C và tỉ lệ lấy mẫu duyệt">
      <div className="grid grid-cols-[minmax(0,3fr)_minmax(0,2fr)] items-start gap-5">
        <QcThresholdsCard />
        {cvat && <CvatCard cvat={cvat} />}
      </div>
    </Page>
  );
}

function CvatCard({ cvat }: { cvat: CvatStatus }) {
  const [editing, setEditing] = useState(!cvat.connected);
  const disconnect = useDisconnectCvat();
  const showError = useErrorToast();
  const ok = cvat.connected && cvat.status === "ok";

  return (
    <Card title="Kết nối CVAT">
      {cvat.connected && (
        <div className={`mb-4 flex items-start gap-2.5 rounded-[10px] px-3.5 py-3 ${ok ? "bg-green-soft text-green-ink" : "bg-red-soft text-red-ink"}`}>
          <span className={`mt-1.5 size-2 rounded-full ${ok ? "bg-green" : "bg-red"}`} />
          <div>
            <p className="t-label">{ok ? "Đã kết nối" : "Token bị CVAT từ chối (hết hạn / thu hồi) – nối lại"}</p>
            {cvat.verified_at && <p className="t-small">kiểm tra lúc {fmtDateTime(cvat.verified_at)}</p>}
          </div>
        </div>
      )}

      {cvat.connected && (
        <dl className="mb-4 grid grid-cols-[110px_1fr] gap-y-2 t-small">
          <dt className="text-ink-2">Máy chủ</dt>
          <dd className="text-right t-code">{cvat.url}</dd>
          <dt className="text-ink-2">Tài khoản</dt>
          <dd className="text-right t-code">{cvat.cvat_username ?? "–"}</dd>
          <dt className="text-ink-2">Token</dt>
          <dd className="text-right t-code">•••• {cvat.token_last4}</dd>
        </dl>
      )}

      {editing ? (
        <ConnectForm defaultUrl={cvat.url} onDone={() => setEditing(false)} onCancel={cvat.connected ? () => setEditing(false) : undefined} />
      ) : (
        <div className="flex gap-2">
          <Button icon="refresh" onClick={() => setEditing(true)}>
            {ok ? "Đổi token" : "Nối lại"}
          </Button>
          <Button variant="ghost" loading={disconnect.isPending} onClick={() => disconnect.mutate(undefined, { onError: showError })}>
            Xóa kết nối
          </Button>
        </div>
      )}
    </Card>
  );
}

function ConnectForm({ defaultUrl, onDone, onCancel }: { defaultUrl: string | null; onDone: () => void; onCancel?: () => void }) {
  const health = useHealth().data;
  const hosts = health?.cvat_allowed_hosts ?? [];
  const urls = [
    ...hosts.map((h) => `https://${h}`),
    ...(health?.allow_insecure_cvat ? ["http://localhost:8080"] : []),
  ];
  const connect = useConnectCvat();
  const toast = useToast();
  const [url, setUrl] = useState(defaultUrl ?? "");
  const [token, setToken] = useState("");
  const selected = url && urls.includes(url) ? url : urls[0] || "";

  const submit = (e: FormEvent) => {
    e.preventDefault();
    connect.mutate(
      { url: selected, token: token.trim() },
      {
        // Không giữ token trong state sau khi gửi (SEC-06).
        onSettled: () => setToken(""),
        onSuccess: (s) => {
          toast({ tone: "ok", text: `Đã nối CVAT · ${s.cvat_username ?? selected}` });
          onDone();
        },
      },
    );
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3.5">
      <Field label="Máy chủ CVAT">
        <select className={inputClass} value={selected} onChange={(e) => setUrl(e.target.value)}>
          {urls.map((u) => (
            <option key={u} value={u}>
              {u === "http://localhost:8080" ? `${u} (CVAT local)` : u}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Access token" hint="CVAT → góc phải trên → Profile → Access tokens → Create. Token được Backend mã hóa, web không hiện lại.">
        <input
          className={`${inputClass} font-mono`}
          type="password"
          autoComplete="off"
          required
          minLength={10}
          maxLength={300}
          value={token}
          onChange={(e) => setToken(e.target.value)}
        />
      </Field>
      <FormError error={connect.error} />
      <div className="flex justify-end gap-2">
        {onCancel && (
          <Button variant="ghost" onClick={onCancel}>
            Hủy
          </Button>
        )}
        <Button type="submit" variant="primary" icon="check" loading={connect.isPending} disabled={!selected}>
          Kiểm tra & lưu
        </Button>
      </div>
    </form>
  );
}

function QcThresholdsCard() {
  const gold = useExperiment("gold_v0_v1").data;
  const calib = useExperiment("qc_calibration").data;
  const t = gold?.thresholds;
  const red = t?.learned_red_below ?? calib?.red_below;
  const green = t?.learned_green_from ?? calib?.green_from;

  return (
    <Card title="Ngưỡng Cổng C · điểm QC (learned)" aside={<span className="flex items-center gap-1.5 t-small text-ink-3"><Icon name="lock" size={14} />chốt từ seed</span>}>
      {red == null || green == null ? (
        <p className="t-small text-ink-3">Chưa có số liệu (qc_calibration / gold_v0_v1 chưa có).</p>
      ) : (
        <>
          <p className="mb-5 t-small text-ink-2">
            Ngưỡng lấy từ phân vị 30/70 điểm cross-validation trên seed và giữ cố định qua các vòng (không chỉnh trên test vàng).
          </p>
          <div className="relative mb-8 mt-8 flex h-2 overflow-visible rounded-full">
            <span className="rounded-l-full bg-red" style={{ width: `${red * 100}%` }} />
            <span className="bg-yellow" style={{ width: `${(green - red) * 100}%` }} />
            <span className="flex-1 rounded-r-full bg-green" />
            {[red, green].map((v) => (
              <span key={v} className="absolute -top-7 -translate-x-1/2 rounded bg-ink px-1.5 py-0.5 t-code text-surface" style={{ left: `${v * 100}%` }}>
                {fmtNum(v, 3)}
              </span>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-2 t-small text-ink-2">
            <RiskChip risk="red" text={`Đỏ < ${fmtNum(red, 3)}`} />
            <RiskChip risk="yellow" text="Vàng ở giữa" />
            <RiskChip risk="green" text={`Xanh ≥ ${fmtNum(green, 3)}`} />
            {calib && <span className="ml-auto">AUC cross-val {fmtNum(calib.auc_cv)} · {calib.objects} object</span>}
          </div>
        </>
      )}

      <h3 className="mb-2 mt-6 t-h3">Lấy mẫu duyệt Cổng D</h3>
      <ul className="flex flex-col divide-y divide-line">
        {RISKS.map((r) => (
          <li key={r} className="flex items-center justify-between py-2">
            <RiskChip risk={r} />
            <span className="t-code">{REVIEW_SAMPLE_PCT[r]}% ảnh</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
