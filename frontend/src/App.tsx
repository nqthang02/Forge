// Định tuyến + chặn trang khi chưa đăng nhập (401 → /login?next=…).
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useMe } from "./api/hooks";
import { AppLayout, Page } from "./components/Layout";
import { ErrorPanel, LoadingPanel } from "./components/StatePanel";
import { ButtonLink } from "./components/ui";
import { AuthPage } from "./pages/AuthPage";
import { BatchDetailPage } from "./pages/BatchDetailPage";
import { BatchesPage } from "./pages/BatchesPage";
import { ComparePage } from "./pages/ComparePage";
import { ImageDetailPage } from "./pages/ImageDetailPage";
import { ModelsPage } from "./pages/ModelsPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ReviewPage } from "./pages/ReviewPage";
import { SettingsPage } from "./pages/SettingsPage";

function RequireAuth() {
  const me = useMe();
  const location = useLocation();
  if (me.isPending) return <div className="p-8"><LoadingPanel text="Đang kiểm tra phiên đăng nhập…" /></div>;
  if (me.isError) return <div className="p-8"><ErrorPanel error={me.error} onRetry={() => void me.refetch()} /></div>;
  if (!me.data) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  return <Outlet />;
}

function NotFound() {
  return (
    <Page crumbs={[{ label: "Không tìm thấy" }]} title="Không tìm thấy" subtitle="Trang hoặc dữ liệu không tồn tại (hoặc thuộc tài khoản khác).">
      <ButtonLink variant="primary" icon="home" to="/" className="self-start">
        Về Tổng quan
      </ButtonLink>
    </Page>
  );
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<OverviewPage />} />
          <Route path="batches" element={<BatchesPage />} />
          <Route path="batches/:id" element={<BatchDetailPage />} />
          <Route path="review" element={<ReviewPage />} />
          <Route path="review/images/:imageId" element={<ImageDetailPage />} />
          <Route path="compare" element={<ComparePage />} />
          <Route path="models" element={<ModelsPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
