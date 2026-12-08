// Thông báo nổi góc phải dưới (Figma "v3/Toast"). Tự ẩn sau 5 giây.
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../api/client";
import { Icon } from "./Icon";

interface ToastItem {
  id: number;
  tone: "ok" | "error";
  text: string;
  link?: { to: string; label: string };
}

type Push = (t: Omit<ToastItem, "id">) => void;

const ToastContext = createContext<Push>(() => {});
export const useToast = () => useContext(ToastContext);

let seq = 0;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: number) => setItems((list) => list.filter((t) => t.id !== id)), []);

  const push = useCallback<Push>(
    (t) => {
      const id = ++seq;
      setItems((list) => [...list.slice(-3), { ...t, id }]);
      setTimeout(() => dismiss(id), 5000);
    },
    [dismiss],
  );

  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="fixed bottom-6 right-6 z-50 flex flex-col items-end gap-2" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className="flex items-center gap-3 rounded-[10px] bg-toast py-2.5 pl-3 pr-3.5 text-white shadow-lg">
            <span className={`grid size-[22px] place-items-center rounded-full ${t.tone === "ok" ? "bg-[#2c9f68]" : "bg-[#e5484d]"}`}>
              <Icon name={t.tone === "ok" ? "check" : "alert"} size={14} />
            </span>
            <p className="max-w-sm t-body font-medium">{t.text}</p>
            {t.link && (
              <Link to={t.link.to} className="t-label text-[#aebbff] underline" onClick={() => dismiss(t.id)}>
                {t.link.label}
              </Link>
            )}
            <button type="button" aria-label="Đóng" className="text-white/60 hover:text-white" onClick={() => dismiss(t.id)}>
              <Icon name="x" size={14} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

/** Toast cho lỗi API theo bảng mã lỗi (bàn giao Backend mục 5). */
export function useErrorToast() {
  const push = useToast();
  return useMemo(
    () => (error: Error) => {
      const apiError = error instanceof ApiError ? error : null;
      if (apiError?.needsCvat) {
        push({ tone: "error", text: error.message, link: { to: "/settings", label: "Kết nối CVAT" } });
      } else if (apiError?.status === 502) {
        push({ tone: "error", text: `${error.message}. Có thể dùng đường "Làm tay".` });
      } else {
        push({ tone: "error", text: error.message });
      }
    },
    [push],
  );
}
