// Định tuyến + chặn trang khi chưa đăng nhập (401 → /login?next=…) + Lazy Loading các trang.
import { Suspense, lazy } from "react";
import { Navigate, Outlet, Route, Routes, useLocation, useParams } from "react-router-dom";
import { useMe } from "./api/hooks";
import { AppLayout, Page } from "./components/Layout";
import { ERROR_COPY, ErrorBoundary, ErrorScreen, errorKind, type ErrorKind } from "./components/ErrorScreen";
import { SkeletonPage } from "./components/ui";
import { AuthPage } from "./pages/AuthPage";

const OverviewPage = lazy(() => import("./pages/OverviewPage").then((m) => ({ default: m.OverviewPage })));
const BatchesPage = lazy(() => import("./pages/BatchesPage").then((m) => ({ default: m.BatchesPage })));
const BatchDetailPage = lazy(() => import("./pages/BatchDetailPage").then((m) => ({ default: m.BatchDetailPage })));
const ReviewPage = lazy(() => import("./pages/ReviewPage").then((m) => ({ default: m.ReviewPage })));
const ImageDetailPage = lazy(() => import("./pages/ImageDetailPage").then((m) => ({ default: m.ImageDetailPage })));
const ComparePage = lazy(() => import("./pages/ComparePage").then((m) => ({ default: m.ComparePage })));
const ModelsPage = lazy(() => import("./pages/ModelsPage").then((m) => ({ default: m.ModelsPage })));
const SettingsPage = lazy(() => import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage })));
const MyImagesPage = lazy(() => import("./pages/MyImagesPage").then((m) => ({ default: m.MyImagesPage })));
const GuidePage = lazy(() => import("./pages/GuidePage").then((m) => ({ default: m.GuidePage })));

function RequireAuth() {
  const me = useMe();
  const location = useLocation();
  if (me.isPending) return <SkeletonPage />;
  if (me.isError) return <ErrorScreen kind={errorKind(me.error) ?? "offline"} detail={me.error.message} onRetry={() => void me.refetch()} fullPage />;
  if (!me.data) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  return <Outlet />;
}

function NotFound() {
  return (
    <Page crumbs={[{ label: "Không tìm thấy" }]} title={null}>
      <ErrorScreen kind="404" />
    </Page>
  );
}

/** Xem trước màn lỗi: /error/404, /error/403, /error/401, /error/500, /error/offline, /error/update. */
function ErrorPreview() {
  const code = useParams().code ?? "404";
  const kind: ErrorKind = code in ERROR_COPY ? (code as ErrorKind) : "404";
  return <ErrorScreen kind={kind} fullPage />;
}

export function App() {
  return (
    <ErrorBoundary>
    <Suspense fallback={<SkeletonPage />}>
      <Routes>
        <Route path="/error/:code" element={<ErrorPreview />} />
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route element={<RequireAuth />}>
          <Route element={<AppLayout />}>
            <Route index element={<OverviewPage />} />
            <Route path="batches" element={<BatchesPage />} />
            <Route path="batches/:id" element={<BatchDetailPage />} />
            <Route path="my-images" element={<MyImagesPage />} />
            <Route path="review" element={<ReviewPage />} />
            <Route path="review/images/:imageId" element={<ImageDetailPage />} />
            <Route path="compare" element={<ComparePage />} />
            <Route path="models" element={<ModelsPage />} />
            <Route path="settings" element={<SettingsPage />} />
            <Route path="guide" element={<GuidePage />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
    </ErrorBoundary>
  );
}
