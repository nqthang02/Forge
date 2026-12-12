// Ảnh của tôi (kế hoạch lưu ảnh cloud 12/12): dung lượng đã dùng / hạn mức, các batch của tài khoản kèm ảnh bìa,
// xóa batch (xác nhận 2 bước, không dùng hộp thoại trình duyệt). Ảnh bìa qua `/images/{id}/original`:
// Backend kiểm quyền rồi trả file hoặc chuyển hướng tới link cloud ký tạm.
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useDeleteBatch, useStorage, useOverlaySrc } from "../api/hooks";
import type { StorageBatch } from "../api/types";
import { Page } from "../components/Layout";
import { Pagination, usePaged } from "../components/Pagination";
import { QueryState, EmptyPanel } from "../components/StatePanel";
import { useErrorToast, useToast } from "../components/Toast";
import { Button, ButtonLink, Card, Meter, SkeletonCard, SkeletonStatStrip, StatCell, StatStrip } from "../components/ui";
import { MissingImage, StatusChip } from "../components/domain";
import { fmtDate, fmtInt } from "../lib/format";

export const fmtBytes = (n: number) =>
  n >= 1024 ** 3 ? `${(n / 1024 ** 3).toFixed(2)} GB` : n >= 1024 ** 2 ? `${(n / 1024 ** 2).toFixed(1)} MB` : `${Math.round(n / 1024)} KB`;

export function MyImagesPage() {
  const storage = useStorage();
  return (
    <Page
      crumbs={[{ label: "Ảnh của tôi" }]}
      title="Ảnh của tôi"
      subtitle="Mọi batch và ảnh của tài khoản đang đăng nhập. Đăng nhập ở máy nào cũng xem được khi Backend lưu ảnh trên cloud."
    >
      <QueryState
        query={storage}
        skeleton={
          <div className="flex flex-col gap-6">
            <SkeletonStatStrip count={4} />
            <SkeletonCard rows={5} label="Đang tải ảnh của bạn…" />
          </div>
        }
      >
        {(s) => (
          <>
            <StatStrip>
              <StatCell label="Nơi lưu ảnh" value={s.storage === "s3" ? "Cloud" : "Máy chủ"} />
              <StatCell label="Batch" value={fmtInt(s.batches.length)} />
              <StatCell label="Ảnh" value={fmtInt(s.batches.reduce((n, b) => n + b.image_count, 0))} />
              <StatCell label="Đã dùng" value={fmtBytes(s.used_bytes)} />
            </StatStrip>
            {s.quota_bytes > 0 && (
              <Card title="Dung lượng" aside={<span className="t-small text-ink-3">{fmtBytes(s.used_bytes)} / {fmtBytes(s.quota_bytes)}</span>}>
                <Meter value={s.used_bytes / s.quota_bytes} tone={s.used_bytes > 0.9 * s.quota_bytes ? "red" : "accent"} />
                {s.storage !== "s3" && (
                  <p className="mt-3 t-small text-ink-3">
                    Backend đang lưu ảnh trên ổ đĩa máy chủ (M26_STORAGE=local): máy khác dùng chung database sẽ không thấy ảnh.
                  </p>
                )}
              </Card>
            )}
            {s.batches.length === 0 ? (
              <EmptyPanel
                title="Chưa có ảnh nào"
                text="Tạo batch bằng cách tải ảnh lên ở trang Batch."
                action={<ButtonLink variant="primary" icon="upload" to="/batches">Tải ảnh lên</ButtonLink>}
              />
            ) : (
              <BatchTiles batches={s.batches} />
            )}
          </>
        )}
      </QueryState>
    </Page>
  );
}

function BatchTiles({ batches }: { batches: StorageBatch[] }) {
  const paged = usePaged(batches, 9);
  const topRef = useRef<HTMLDivElement>(null);
  return (
    <div ref={topRef} className="flex scroll-mt-20 flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {paged.items.map((b) => (
          <BatchTile key={b.id} batch={b} />
        ))}
      </div>
      <Pagination page={paged.page} pages={paged.pages} total={paged.total} perPage={paged.perPage} onPage={paged.setPage} unit="batch" scrollTo={topRef} />
    </div>
  );
}

function Cover({ url }: { url: string | null }) {
  const src = useOverlaySrc(url ?? "");
  const [broken, setBroken] = useState(false);
  if (!url || !src || broken)
    return (
      <div className="flex h-40 items-center justify-center">
        <MissingImage compact />
      </div>
    );
  return <img src={src} alt="" loading="lazy" onError={() => setBroken(true)} className="h-40 w-full object-cover" />;
}

function BatchTile({ batch }: { batch: StorageBatch }) {
  const del = useDeleteBatch();
  const toast = useToast();
  const showError = useErrorToast();
  const [confirm, setConfirm] = useState(false);
  const onDelete = () =>
    del.mutate(batch.id, {
      onSuccess: () => toast({ tone: "ok", text: `Đã xóa batch ${batch.name}` }),
      onError: (e) => {
        setConfirm(false);
        showError(e);
      },
    });
  return (
    <Card className="overflow-hidden" bodyClassName="p-0">
      <Link to={`/batches/${batch.id}`} className="block overflow-hidden rounded-t-[14px] bg-sunken">
        <Cover url={batch.cover_url} />
      </Link>
      <div className="flex flex-col gap-2 px-5 py-4">
        <div className="flex items-start justify-between gap-2">
          <Link to={`/batches/${batch.id}`} className="t-h3 hover:underline [overflow-wrap:anywhere]">
            {batch.name}
          </Link>
          <StatusChip status={batch.status} />
        </div>
        <p className="t-small text-ink-3">
          {fmtInt(batch.image_count)} ảnh · {fmtBytes(batch.bytes)} · tạo {fmtDate(batch.created_at)}
        </p>
        {confirm ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className="t-small text-ink-2">Xóa hẳn batch, ảnh, overlay và số đo? Task trên CVAT giữ nguyên.</span>
            <Button variant="primary" icon="x" loading={del.isPending} onClick={onDelete}>
              Xóa hẳn
            </Button>
            <button type="button" className="t-small text-ink-3 hover:underline" onClick={() => setConfirm(false)}>
              Hủy
            </button>
          </div>
        ) : (
          <div className="flex gap-2">
            <ButtonLink to={`/batches/${batch.id}`} icon="arrow-right">Mở batch</ButtonLink>
            <Button variant="ghost" icon="x" disabled={batch.status === "ai_running"} onClick={() => setConfirm(true)}>
              Xóa
            </Button>
          </div>
        )}
      </div>
    </Card>
  );
}
