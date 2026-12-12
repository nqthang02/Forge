// Cài đặt: Kết nối CVAT của người dùng (FR-F13) + ngưỡng Cổng C và tỉ lệ mẫu duyệt (chỉ xem – Pipeline chốt từ seed).
import { useState, type FormEvent, type KeyboardEvent } from "react";
import { useConnectCvat, useDisconnectCvat, useExperiment, useHealth, useMe } from "../api/hooks";
import { RISKS, type CvatStatus } from "../api/types";
import { RiskChip } from "../components/domain";
import { Icon } from "../components/Icon";
import { Page } from "../components/Layout";
import { Reveal } from "../components/motion";
import { useErrorToast, useToast } from "../components/Toast";
import { Button, Card, Field, FormError, Segmented, inputClass } from "../components/ui";
import { REVIEW_SAMPLE_PCT } from "../labels";
import { fmtDateTime, fmtNum } from "../lib/format";

export function SettingsPage() {
  const cvat = useMe().data?.cvat;
  return (
    <Page crumbs={[{ label: "Cài đặt" }]} title="Cài đặt" subtitle="Kết nối CVAT của bạn, ngưỡng Cổng C và tỉ lệ lấy mẫu duyệt">
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <QcThresholdsCard />
        {cvat && (
          <Reveal delay={0.05}>
            <CvatCard cvat={cvat} />
          </Reveal>
        )}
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
        <div className={`mb-4 flex items-start gap-2.5 rounded-md px-3.5 py-3 ${ok ? "bg-green-soft text-green-ink" : "bg-red-soft text-red-ink"}`}>
          <span className={`mt-1.5 size-2 rounded-full ${ok ? "bg-green" : "bg-red"}`} />
          <div>
            <p className="t-label">{ok ? "Đã kết nối" : "Token bị CVAT từ chối (hết hạn / thu hồi) – nối lại"}</p>
            {cvat.verified_at && <p className="t-small">kiểm tra lúc {fmtDateTime(cvat.verified_at)}</p>}
          </div>
        </div>
      )}

      {cvat.connected && (
        <dl className="mb-4 grid grid-cols-[110px_minmax(0,1fr)] gap-y-2 t-small [&>dd]:truncate">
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
            {ok ? "Đổi kết nối" : "Nối lại"}
          </Button>
          <Button variant="ghost" loading={disconnect.isPending} onClick={() => disconnect.mutate(undefined, { onError: showError })}>
            Xóa kết nối
          </Button>
        </div>
      )}
    </Card>
  );
}

type ConnectMode = "login" | "token";

function ConnectForm({ defaultUrl, onDone, onCancel }: { defaultUrl: string | null; onDone: () => void; onCancel?: () => void }) {
  const health = useHealth().data;
  const servers = health?.cvat_servers ?? (health?.cvat_allowed_hosts ?? []).map((h) => `https://${h}`);
  const connect = useConnectCvat();
  const toast = useToast();
  const [mode, setMode] = useState<ConnectMode>("login");
  const [server, setServer] = useState(defaultUrl ?? "");
  const [username, setUsername] = useState("");
  const [secret, setSecret] = useState(""); // mật khẩu hoặc token – xóa ngay sau khi gửi (SEC-06)
  const selected = server || servers[0] || "";
  const isLocal = selected.startsWith("http://");

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const body = mode === "login" ? { url: selected, username: username.trim(), password: secret } : { url: selected, token: secret.trim() };
    connect.mutate(body, {
      // Sai thì GIỮ mật khẩu để bấm "Hiện" xem lại; nối xong mới xóa khỏi state (SEC-06).
      onSuccess: (s) => {
        setSecret("");
        toast({ tone: "ok", text: `Đã nối CVAT · ${s.cvat_username ?? selected}` });
        onDone();
      },
    });
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3.5">
      <Field label="Máy chủ CVAT" hint={isLocal ? "CVAT cài trên máy này bằng Docker (cvat/local/README.md)." : undefined}>
        <select className={inputClass} value={selected} onChange={(e) => setServer(e.target.value)}>
          {servers.map((u) => (
            <option key={u} value={u}>
              {u}
              {u.startsWith("http://") ? " (CVAT local)" : ""}
            </option>
          ))}
        </select>
      </Field>
      <Segmented<ConnectMode>
        value={mode}
        onChange={(m) => {
          setMode(m);
          setSecret("");
        }}
        options={[
          { value: "login", label: "Đăng nhập" },
          { value: "token", label: "Access token" },
        ]}
      />
      {mode === "login" ? (
        <>
          <Field label="Tài khoản CVAT">
            <input className={inputClass} autoComplete="username" required maxLength={150} value={username} onChange={(e) => setUsername(e.target.value)} />
          </Field>
          <Field label="Mật khẩu" hint="Mật khẩu của chính CVAT đã chọn ở trên. Chỉ dùng một lần để tạo access token “M26 web” (90 ngày); Backend không lưu mật khẩu.">
            <SecretInput value={secret} onChange={setSecret} autoComplete="current-password" maxLength={200} />
          </Field>
        </>
      ) : (
        <Field label="Access token" hint="CVAT → góc phải trên → Profile → Access tokens → Create. Token được Backend mã hóa, web không hiện lại.">
          <SecretInput value={secret} onChange={setSecret} autoComplete="off" minLength={10} maxLength={300} mono />
        </Field>
      )}
      <FormError error={connect.error} />
      <div className="flex justify-end gap-2">
        {onCancel && (
          <Button variant="ghost" onClick={onCancel}>
            Hủy
          </Button>
        )}
        <Button type="submit" variant="primary" icon="check" loading={connect.isPending} disabled={!selected}>
          {mode === "login" ? "Đăng nhập & lưu" : "Kiểm tra & lưu"}
        </Button>
      </div>
    </form>
  );
}

/** Ô mật khẩu/token có nút Hiện/Ẩn + cảnh báo Caps Lock và dấu cách thừa (hai lỗi gõ hay gặp). */
function SecretInput(props: { value: string; onChange: (v: string) => void; autoComplete: string; minLength?: number; maxLength: number; mono?: boolean }) {
  const { value, onChange, autoComplete, minLength, maxLength, mono } = props;
  const [show, setShow] = useState(false);
  const [caps, setCaps] = useState(false);
  const spaces = value !== "" && value !== value.trim();
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => setCaps(e.getModifierState("CapsLock"));
  return (
    <div className="flex flex-col gap-1">
      <div className="relative">
        <input
          className={`${inputClass} pr-16 ${mono ? "font-mono" : ""}`}
          type={show ? "text" : "password"}
          autoComplete={autoComplete}
          spellCheck={false}
          autoCapitalize="off"
          required
          minLength={minLength}
          maxLength={maxLength}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKey}
          onKeyUp={onKey}
        />
        <button
          type="button"
          onClick={() => setShow((v) => !v)}
          aria-label={show ? "Ẩn" : "Hiện"}
          className="absolute inset-y-0 right-2 my-auto h-7 rounded-md px-2 t-label text-ink-3 hover:bg-surface-2 hover:text-ink"
        >
          {show ? "Ẩn" : "Hiện"}
        </button>
      </div>
      {caps && <p className="t-small text-yellow-ink">Đang bật Caps Lock.</p>}
      {spaces && <p className="t-small text-yellow-ink">Có dấu cách ở đầu hoặc cuối – kiểm tra lại.</p>}
    </div>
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
