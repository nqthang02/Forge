// Ba trạng thái dùng chung cho mọi trang: đang tải · chưa có dữ liệu · lỗi (Figma "StatePanel v3").
import type { ReactNode } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import * as m from "motion/react-m";
import { DUR, EASE_OUT } from "../lib/motion";
import { Icon } from "./Icon";
import { ErrorScreen, errorKind } from "./ErrorScreen";
import { Page, type Crumb } from "./Layout";
import { Button, SkeletonCard } from "./ui";

const box = "flex flex-col items-center justify-center gap-1 rounded-2xl border border-dashed border-line-strong bg-sunken/60 backdrop-blur-sm px-6 py-12 text-center";

/** Khung chờ mặc định: thẻ kính skeleton (giao diện Aurora Glass); `text` đọc cho trình đọc màn hình. */
export function LoadingPanel({ text = "Đang tải dữ liệu…" }: { text?: string }) {
  return <SkeletonCard rows={4} label={text} />;
}

export function EmptyPanel({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return (
    <div className={box}>
      <span className="mb-3 grid size-11 place-items-center rounded-full bg-accent-soft text-accent">
        <Icon name="inbox" size={20} />
      </span>
      <p className="t-h3">{title}</p>
      {text && <p className="max-w-md t-small text-ink-2">{text}</p>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function ErrorPanel({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  // 404 / 403 / 401 / 5xx / mất kết nối: màn lỗi có minh hoạ + hướng đi tiếp; lỗi khác giữ thông điệp gốc.
  const kind = errorKind(error);
  if (kind) return <ErrorScreen kind={kind} detail={error.message} onRetry={kind === "404" || kind === "403" || kind === "401" ? undefined : onRetry} compact />;
  return (
    <div className={box} role="alert">
      <span className="mb-3 grid size-11 place-items-center rounded-full bg-red-soft text-red">
        <Icon name="alert" size={20} />
      </span>
      <p className="t-h3">Không tải được dữ liệu</p>
      <p className="max-w-md t-small text-ink-2">{error.message}</p>
      {onRetry && (
        <Button icon="refresh" className="mt-3" onClick={onRetry}>
          Thử lại
        </Button>
      )}
    </div>
  );
}

/** Hiện loading/lỗi của một query; có dữ liệu thì vẽ `children(data)`.
 *  Khung bọc mặc định `flex flex-col gap-6` để các khối con cách nhau đúng nhịp của trang (trước đây khung không có gap
 *  nên các khối dính nhau). Trang cần lưới riêng thì truyền `className`. */
export function QueryState<T>({
  query,
  children,
  className = "flex flex-col gap-6",
  skeleton,
  errorCrumbs,
}: {
  query: UseQueryResult<T>;
  /** Query bọc cả trang (chi tiết batch/ảnh…): lỗi vẫn hiện trong khung trang có thanh trên + breadcrumb. */
  errorCrumbs?: Crumb[];
  children: (data: T) => ReactNode;
  className?: string;
  /** Khung chờ có cùng bố cục với nội dung (vd. SkeletonTable, SkeletonGrid); mặc định một thẻ skeleton. */
  skeleton?: ReactNode;
}) {
  if (query.isPending) return <>{skeleton ?? <LoadingPanel />}</>;
  if (query.isError) {
    const panel = <ErrorPanel error={query.error} onRetry={() => void query.refetch()} />;
    return errorCrumbs ? (
      <Page crumbs={errorCrumbs} title={null}>
        {panel}
      </Page>
    ) : (
      panel
    );
  }
  return (
    <m.div className={className} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: DUR.fast, ease: EASE_OUT }}>
      {children(query.data)}
    </m.div>
  );
}
