// Lớp gọi API duy nhất của web. Mọi request: cookie phiên (credentials: include);
// request ghi: header X-Requested-With (SEC-03). VITE_USE_MOCK=1 → bộ giả lập trong bộ nhớ.

export const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
// Bật mock: VITE_USE_MOCK=1 trong .env, hoặc `npm run dev:mock` (mode "mock").
// Viết dạng so sánh hằng để Vite thay giá trị lúc build → bản build thật loại hẳn code mock.
export const USE_MOCK =
  import.meta.env.MODE === "mock" || import.meta.env.VITE_USE_MOCK === "1" || import.meta.env.VITE_USE_MOCK === "true";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
  }

  /** 409 vì chưa nối CVAT / token hỏng (khác 409 sai trạng thái batch). */
  get needsCvat(): boolean {
    return this.status === 409 && this.message.includes("Kết nối CVAT");
  }
}

export type Method = "GET" | "POST" | "PUT" | "DELETE";

export interface UploadProgress {
  loaded: number;
  total: number;
}

export interface RequestOptions {
  method?: Method;
  json?: unknown;
  form?: FormData;
  /** Chỉ cho request có `form`: báo số byte đã gửi (dùng XMLHttpRequest vì fetch chưa có tiến trình tải lên). */
  onUploadProgress?: (p: UploadProgress) => void;
  /** Hủy request (vd. người dùng bấm Hủy khi đang tải ảnh). */
  signal?: AbortSignal;
}

// Nạp bộ giả lập theo nhu cầu: bản build thật không chứa code mock.
const mockModule = USE_MOCK ? import("../mocks/server") : null;

const abortError = () => new ApiError(0, "Đã hủy tải lên");

/** Tổng dung lượng file trong FormData (để giả lập tiến trình ở chế độ mock). */
function formBytes(form: FormData): number {
  let n = 0;
  form.forEach((v) => {
    if (typeof v !== "string") n += v.size;
  });
  return n;
}

async function mockUpload(form: FormData, onProgress: (p: UploadProgress) => void, signal?: AbortSignal) {
  const total = Math.max(1, formBytes(form));
  const steps = 16;
  for (let i = 1; i <= steps; i++) {
    if (signal?.aborted) throw abortError();
    await new Promise((r) => setTimeout(r, 90));
    onProgress({ loaded: Math.round((total * i) / steps), total });
  }
}

function xhrUpload<T>(url: string, method: Method, form: FormData, onProgress: (p: UploadProgress) => void, signal?: AbortSignal): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(method, url);
    xhr.withCredentials = true;
    xhr.setRequestHeader("X-Requested-With", "m26-web");
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress({ loaded: e.loaded, total: e.total });
    };
    xhr.onerror = () => reject(new ApiError(0, "Không kết nối được Backend – kiểm tra server rồi thử lại"));
    xhr.onabort = () => reject(abortError());
    xhr.onload = () => {
      let body: unknown = null;
      try {
        body = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        body = null;
      }
      if (xhr.status === 204) return resolve(undefined as T);
      if (xhr.status < 200 || xhr.status >= 300) {
        const detail = (body as { detail?: unknown } | null)?.detail;
        return reject(new ApiError(xhr.status, typeof detail === "string" ? detail : `Lỗi HTTP ${xhr.status}`));
      }
      resolve(body as T);
    };
    if (signal) {
      if (signal.aborted) return reject(abortError());
      signal.addEventListener("abort", () => xhr.abort(), { once: true });
    }
    xhr.send(form);
  });
}

export async function api<T>(path: string, { method = "GET", json, form, onUploadProgress, signal }: RequestOptions = {}): Promise<T> {
  if (mockModule) {
    if (form && onUploadProgress) await mockUpload(form, onUploadProgress, signal);
    return (await mockModule).handle<T>(method, path, json ?? form);
  }
  if (form && onUploadProgress) return xhrUpload<T>(API_URL + path, method, form, onUploadProgress, signal);

  const headers: Record<string, string> = {};
  if (method !== "GET") headers["X-Requested-With"] = "m26-web";
  if (json !== undefined) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(API_URL + path, {
      method,
      credentials: "include",
      headers,
      body: form ?? (json === undefined ? undefined : JSON.stringify(json)),
      signal,
    });
  } catch {
    if (signal?.aborted) throw abortError();
    throw new ApiError(0, "Không kết nối được Backend – kiểm tra server rồi thử lại");
  }

  if (res.status === 204) return undefined as T;
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
    const detail = typeof body?.detail === "string" ? body.detail : `Lỗi HTTP ${res.status}`;
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}
