import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router-dom";
import { ApiError } from "./api/client";
import { keys } from "./api/hooks";
import { App } from "./App";
import { MotionRoot } from "./components/motion";
import { ToastProvider } from "./components/Toast";
import "./index.css";

// Phiên hết hạn ở bất kỳ request nào → xóa người dùng → RequireAuth chuyển sang /login.
const onError = (error: Error) => {
  if (error instanceof ApiError && error.status === 401) queryClient.setQueryData(keys.me, null);
};

const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError }),
  mutationCache: new MutationCache({ onError }),
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
      // Lỗi 4xx là dứt khoát (sai trạng thái, không có, chưa đăng nhập) → không thử lại.
      retry: (count, error) => !(error instanceof ApiError && error.status >= 400 && error.status < 500) && count < 2,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <MotionRoot>
          <ToastProvider>
            <App />
          </ToastProvider>
        </MotionRoot>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
