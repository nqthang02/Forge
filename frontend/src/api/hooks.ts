// Hook TanStack Query cho mọi endpoint. Trang chỉ dùng các hook này, không gọi api() trực tiếp.
import { useEffect } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { API_URL, api, ApiError, USE_MOCK, type UploadProgress } from "./client";
import type {
  BatchCreate,
  BatchDetail,
  BatchSummary,
  Compare,
  CvatConnectBody,
  CvatStatus,
  ExperimentName,
  ExperimentReport,
  Experiments,
  GatesOut,
  Health,
  ImageDetail,
  ImagePage,
  InvalidImage,
  Kind,
  MetricsHistoryPoint,
  ModelVersion,
  PerImageRow,
  Preflight,
  Risk,
  Status,
  StatusOut,
  StorageOverview,
  UploadOut,
  User,
} from "./types";

export const keys = {
  health: ["health"] as const,
  me: ["me"] as const,
  batches: ["batches"] as const,
  history: ["metrics-history"] as const,
  batch: (id: number) => ["batch", id] as const,
  gates: (id: number) => ["gates", id] as const,
  invalid: (id: number) => ["invalid", id] as const,
  images: (id: number) => ["images", id] as const,
  image: (id: number) => ["image", id] as const,
  compare: (id: number) => ["compare", id] as const,
  preflight: (id: number) => ["preflight", id] as const,
  perImage: (id: number) => ["per-image", id] as const,
  experiment: (name: string) => ["experiment", name] as const,
  models: ["models"] as const,
  storage: ["me-storage"] as const,
};

// ---------------- Tài khoản + CVAT ----------------

export const useHealth = () =>
  useQuery({ queryKey: keys.health, queryFn: () => api<Health>("/health"), staleTime: Infinity });

/** Người đang đăng nhập; `null` = chưa đăng nhập (401). */
export const useMe = () =>
  useQuery({
    queryKey: keys.me,
    queryFn: async () => {
      try {
        return await api<User>("/auth/me");
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    staleTime: 60_000,
  });

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string }) => api<User>("/auth/login", { method: "POST", json: body }),
    onSuccess: (user) => qc.setQueryData(keys.me, user),
  });
}

export function useRegister() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string; display_name: string }) =>
      api<User>("/auth/register", { method: "POST", json: body }),
    onSuccess: (user) => qc.setQueryData(keys.me, user),
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/auth/logout", { method: "POST" }),
    onSuccess: () => {
      qc.clear();
      qc.setQueryData(keys.me, null);
    },
  });
}

function useSetCvat() {
  const qc = useQueryClient();
  return (cvat: CvatStatus) => qc.setQueryData<User | null>(keys.me, (me) => (me ? { ...me, cvat } : me));
}

export function useConnectCvat() {
  const setCvat = useSetCvat();
  return useMutation({
    mutationFn: (body: CvatConnectBody) => api<CvatStatus>("/me/cvat", { method: "PUT", json: body }),
    onSuccess: setCvat,
  });
}

export function useDisconnectCvat() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/me/cvat", { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.me }),
  });
}

// ---------------- Batch ----------------

export const useBatches = () =>
  useQuery({ queryKey: keys.batches, queryFn: () => api<BatchSummary[]>("/batches") });

/** ai_running: hỏi lại mỗi 3 giây (FR-F04); in_cvat: 30 giây để cập nhật stage/state job (FR-B12). */
function pollInterval(status: Status | undefined): number | false {
  if (status === "ai_running") return 3_000;
  if (status === "in_cvat") return 30_000;
  return false;
}

export function useBatch(id: number | undefined) {
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: keys.batch(id ?? 0),
    queryFn: () => api<BatchDetail>(`/batches/${id}`),
    enabled: id !== undefined,
    refetchInterval: (q) => pollInterval(q.state.data?.status),
  });
  // Trạng thái đổi (vd. ai_running → ai_done) thì danh sách batch và gates cũng phải cập nhật.
  const status = query.data?.status;
  useEffect(() => {
    if (status) {
      void qc.invalidateQueries({ queryKey: keys.batches });
      if (id !== undefined) void qc.invalidateQueries({ queryKey: keys.gates(id) });
    }
  }, [status, id, qc]);
  return query;
}

export const useBatchGates = (id: number | undefined, status?: Status) =>
  useQuery({
    queryKey: keys.gates(id ?? 0),
    queryFn: () => api<GatesOut>(`/batches/${id}/gates`),
    enabled: id !== undefined,
    refetchInterval: pollInterval(status),
  });

export const useInvalidImages = (id: number, enabled: boolean) =>
  useQuery({
    queryKey: keys.invalid(id),
    queryFn: () => api<InvalidImage[]>(`/batches/${id}/invalid`),
    enabled,
    staleTime: Infinity,
  });

/** Sau mỗi hành động trên batch: nạp lại chi tiết + gates + danh sách. */
function useRefreshBatch() {
  const qc = useQueryClient();
  return (id: number) =>
    Promise.all([
      qc.invalidateQueries({ queryKey: keys.batch(id) }),
      qc.invalidateQueries({ queryKey: keys.gates(id) }),
      qc.invalidateQueries({ queryKey: keys.batches }),
      qc.invalidateQueries({ queryKey: keys.history }),
      qc.invalidateQueries({ queryKey: keys.preflight(id) }),
      qc.invalidateQueries({ queryKey: keys.compare(id) }),
      qc.invalidateQueries({ queryKey: keys.perImage(id) }),
    ]);
}

export interface UploadRequest {
  form: FormData;
  onUploadProgress?: (p: UploadProgress) => void;
  signal?: AbortSignal;
}

export function useCreateBatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: BatchCreate | FormData | UploadRequest) =>
      body instanceof FormData
        ? api<BatchDetail>("/batches/upload", { method: "POST", form: body })
        : "form" in body
          ? api<BatchDetail>("/batches/upload", { method: "POST", form: body.form, onUploadProgress: body.onUploadProgress, signal: body.signal })
          : api<BatchDetail>("/batches", { method: "POST", json: body }),
    onSuccess: (batch) => {
      qc.setQueryData(keys.batch(batch.id), batch);
      void qc.invalidateQueries({ queryKey: keys.batches });
    },
  });
}

// ---------------- Ảnh của tôi ----------------

export const useStorage = () =>
  useQuery({ queryKey: keys.storage, queryFn: () => api<StorageOverview>("/me/storage") });

/** Xóa batch của mình: DB + file trên máy chạy Backend + trên cloud. Không xóa task trên CVAT. */
export function useDeleteBatch() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/batches/${id}`, { method: "DELETE" }),
    onSuccess: (_, id) => {
      qc.removeQueries({ queryKey: keys.batch(id) });
      void qc.invalidateQueries({ queryKey: keys.storage });
      void qc.invalidateQueries({ queryKey: keys.batches });
      void qc.invalidateQueries({ queryKey: keys.history });
    },
  });
}

export type BatchAction = "run" | "push" | "pull" | "measure";

const ACTION_PATH: Record<BatchAction, string> = {
  run: "run",
  push: "cvat/push",
  pull: "cvat/pull",
  measure: "measure",
};

/** Nút chính của từng bước (#6, #11, #13, #15). Lỗi (kể cả 409) vẫn nạp lại batch để giao diện đúng trạng thái. */
export function useBatchAction(id: number) {
  const refresh = useRefreshBatch();
  return useMutation({
    mutationFn: (action: BatchAction) => api<StatusOut>(`/batches/${id}/${ACTION_PATH[action]}`, { method: "POST" }),
    onSettled: () => refresh(id),
  });
}

export function useManualTasks(id: number) {
  const refresh = useRefreshBatch();
  return useMutation({
    mutationFn: (items: { kind: Kind; cvat_task_id: number }[]) =>
      api<StatusOut>(`/batches/${id}/cvat/tasks`, { method: "PUT", json: items }),
    onSettled: () => refresh(id),
  });
}

export function useUploadResults(id: number) {
  const refresh = useRefreshBatch();
  return useMutation({
    mutationFn: (form: FormData) => api<UploadOut>(`/batches/${id}/cvat/upload`, { method: "POST", form }),
    onSettled: () => refresh(id),
  });
}

// ---------------- Ảnh ----------------

export interface ImageFilter {
  risk?: Risk;
  sample?: boolean;
  changed?: boolean;
  page: number;
}

export const PAGE_SIZE = 24;

export function useImages(batchId: number, { risk, sample, changed, page }: ImageFilter, enabled: boolean) {
  const params = new URLSearchParams({ page: String(page), size: String(PAGE_SIZE) });
  if (risk) params.set("risk", risk);
  if (sample) params.set("sample", "true");
  if (changed !== undefined) params.set("changed", String(changed));
  const query = params.toString();
  return useQuery({
    queryKey: [...keys.images(batchId), query],
    queryFn: () => api<ImagePage>(`/batches/${batchId}/images?${query}`),
    enabled,
    placeholderData: keepPreviousData,
  });
}

/** Toàn bộ id ảnh của một nhóm (tab Phân loại), đúng thứ tự lưới (QC thấp → cao): dùng cho nút ‹ › ở Chi tiết ảnh.
 *  Gọi từng trang 100 ảnh tới hết (batch thường ≤ 50 ảnh nên chỉ 1 lần gọi). */
export function useImageSequence(batchId: number | undefined, filter: Omit<ImageFilter, "page"> | null) {
  const params = new URLSearchParams({ size: "100" });
  if (filter?.risk) params.set("risk", filter.risk);
  if (filter?.sample) params.set("sample", "true");
  if (filter?.changed !== undefined) params.set("changed", String(filter.changed));
  const query = params.toString();
  return useQuery({
    queryKey: [...keys.images(batchId ?? 0), "seq", query],
    queryFn: async () => {
      const ids: number[] = [];
      for (let page = 1; page <= 50; page++) {
        const res = await api<ImagePage>(`/batches/${batchId}/images?${query}&page=${page}`);
        ids.push(...res.items.map((i) => i.id));
        if (res.items.length === 0 || ids.length >= res.total) break;
      }
      return ids;
    },
    enabled: batchId !== undefined && filter !== null,
    staleTime: 60_000,
  });
}

export const useImage = (id: number) =>
  useQuery({ queryKey: keys.image(id), queryFn: () => api<ImageDetail>(`/images/${id}`), staleTime: Infinity });

/** Tải trước chi tiết ảnh (ảnh kế bên khi bấm ‹ ›) để chuyển ảnh không phải chờ. */
export function usePrefetchImage() {
  const qc = useQueryClient();
  return (id: number) =>
    qc.prefetchQuery({ queryKey: keys.image(id), queryFn: () => api<ImageDetail>(`/images/${id}`), staleTime: Infinity });
}

/** Ảnh overlay PNG do Backend vẽ sẵn (`/images/{id}/overlay`, cần cookie → web và API cùng site).
 *  Chế độ mock: bộ giả lập trả data URI qua cùng đường dẫn. */
export function useOverlaySrc(path: string): string | undefined {
  const mock = useQuery({ queryKey: ["overlay", path], queryFn: () => api<string>(path), enabled: USE_MOCK, staleTime: Infinity });
  return USE_MOCK ? mock.data : API_URL + path;
}

export const fetchCvatUrl = (imageId: number, branch: "pilot" | "baseline") =>
  api<{ url: string }>(`/images/${imageId}/cvat-url?branch=${branch}`).then((r) => r.url);

// ---------------- Chỉ số ----------------

export const useCompare = (batchId: number | undefined) =>
  useQuery({
    queryKey: keys.compare(batchId ?? 0),
    queryFn: () => api<Compare>(`/metrics/compare?batch_id=${batchId}`),
    enabled: batchId !== undefined,
  });

/** File kết quả Pipeline; chưa có file (404) → `null` để trang hiện "Chưa có số liệu". */
export const useExperiment = <N extends ExperimentName>(name: N) =>
  useQuery({
    queryKey: keys.experiment(name),
    queryFn: async () => {
      try {
        return await api<Experiments[N]>(`/experiments/${name}`);
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      }
    },
    staleTime: 5 * 60_000,
  });

/** Kiểm tra trước khi Đo (thẻ "Hoàn tất & đo"); chỉ gọi khi batch ≥ results_pulled. */
export const usePreflight = (batchId: number, enabled: boolean) =>
  useQuery({
    queryKey: keys.preflight(batchId),
    queryFn: () => api<Preflight>(`/batches/${batchId}/measure/preflight`),
    enabled,
  });

export const usePerImage = (batchId: number | undefined) =>
  useQuery({
    queryKey: keys.perImage(batchId ?? 0),
    queryFn: () => api<PerImageRow[]>(`/metrics/per_image?batch_id=${batchId}`),
    enabled: batchId !== undefined,
  });

/** Báo cáo thí nghiệm gộp; chưa có file (404) → null. */
export const useExperimentReport = (name: string | null | undefined) =>
  useQuery({
    queryKey: keys.experiment(name ?? ""),
    queryFn: async () => {
      try {
        return await api<ExperimentReport>(`/experiments/${name}`);
      } catch (e) {
        if (e instanceof ApiError && e.status === 404) return null;
        throw e;
      }
    },
    enabled: !!name,
    staleTime: 60_000,
  });

/** Link tải CSV số liệu theo ảnh (cookie phiên đi kèm vì cùng site). */
export const perImageCsvUrl = (batchId: number) => `${API_URL}/metrics/per_image.csv?batch_id=${batchId}`;

/** Chuỗi số đo theo batch (#30). API chưa có (Backend cũ) → mảng rỗng, trang vẫn chạy. */
export const useMetricsHistory = (enabled = true) =>
  useQuery({
    queryKey: keys.history,
    queryFn: async () => {
      try {
        return await api<MetricsHistoryPoint[]>("/metrics/history?limit=20");
      } catch (e) {
        if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return [];
        throw e;
      }
    },
    enabled,
    staleTime: 30_000,
  });

export const useModels = () => useQuery({ queryKey: keys.models, queryFn: () => api<ModelVersion[]>("/models") });
