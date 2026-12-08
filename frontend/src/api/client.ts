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

export interface RequestOptions {
  method?: Method;
  json?: unknown;
  form?: FormData;
}

// Nạp bộ giả lập theo nhu cầu: bản build thật không chứa code mock.
const mockModule = USE_MOCK ? import("../mocks/server") : null;

export async function api<T>(path: string, { method = "GET", json, form }: RequestOptions = {}): Promise<T> {
  if (mockModule) return (await mockModule).handle<T>(method, path, json ?? form);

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
    });
  } catch {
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
