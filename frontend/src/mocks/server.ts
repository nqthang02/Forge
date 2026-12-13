// Bộ giả lập Backend trong bộ nhớ (VITE_USE_MOCK=1). Hình dạng JSON giống backend/api-examples/;
// các hành động ghi đổi trạng thái batch y như Backend (SRS 4.2) để chạy trọn luồng không cần server.
import { ApiError, type Method } from "../api/client";
import type {
  PerImageRow,
  Preflight,
  BatchDetail,
  BatchSummary,
  Compare,
  CvatStatus,
  ImageDetail,
  ImageItem,
  ImageObject,
  Kind,
  Risk,
  Status,
  User,
} from "../api/types";
import { reached } from "../labels";

const CVAT = "https://cvat.edufun.ai";
const MOCK_SERVER = { url: CVAT, version: "2.76.0", sam2: true, checked_at: "2026-12-11T03:40:00Z" };
const LABELS = ["car", "truck", "bus", "pedestrian", "rider", "motorcycle", "bicycle", "train"];
const RISK_COLOR: Record<Risk, string> = { red: "#e5484d", yellow: "#e2a21b", green: "#2c9f68" };
const AI_MS_PER_IMAGE = 250;

// ---------- Số giả cố định theo hạt giống ----------
function rand(seed: number) {
  let s = seed % 2147483647 || 1;
  return () => (s = (s * 16807) % 2147483647) / 2147483647;
}

interface MockImage extends ImageItem {
  batch_id: number;
  objects: ImageObject[];
  half: "H1" | "H2";
}

function makeImages(batchId: number, count: number): MockImage[] {
  const r = rand(batchId * 7919);
  return Array.from({ length: count }, (_, i) => {
    const id = batchId * 1000 + i;
    const qc = Math.round(r() * 100) / 100;
    const risk: Risk = qc < 0.37 ? "red" : qc < 0.6 ? "yellow" : "green";
    const objects: ImageObject[] = Array.from({ length: 2 + Math.floor(r() * 6) }, (_, k) => {
      const w = 60 + r() * 220;
      const h = 40 + r() * 140;
      const pWrong = Math.round((1 - qc) * r() * 100) / 100;
      return {
        id: id * 10 + k,
        label: LABELS[Math.floor(r() * (k === 0 ? 3 : LABELS.length))],
        bbox: [Math.round(r() * (1280 - w)), Math.round(300 + r() * (380 - h)), Math.round(w), Math.round(h)],
        score: Math.round((0.3 + r() * 0.7) * 100) / 100,
        flag: pWrong > 0.5 ? "suspect" : "ok",
        source: r() > 0.9 ? "recovered" : "detected",
        sam_score: Math.round((0.5 + r() * 0.5) * 100) / 100,
        box_mask_iou: Math.round((0.3 + qc * 0.7) * 100) / 100,
        p_wrong: pWrong,
      };
    });
    const reasons = [
      ...(objects.some((o) => o.flag === "suspect") ? ["suspect_box"] : []),
      ...(objects.some((o) => o.box_mask_iou < 0.5) ? ["low_box_mask_iou"] : []),
    ];
    const name = `${(0xb1c66a42 + id * 977).toString(16).slice(-8)}-${(0x6f7d68ca + id * 131).toString(16).slice(-8)}.jpg`;
    return {
      id,
      batch_id: batchId,
      file_name: name,
      risk,
      qc_score: qc,
      reasons,
      object_count: objects.length,
      night: r() > 0.7,
      in_review_sample: risk === "red" || r() < (risk === "yellow" ? 0.2 : 0.05),
      changed: risk === "red" ? true : risk === "yellow" ? r() > 0.65 : false,
      overlay_url: `/images/${id}/overlay`,
      objects,
      half: i % 2 ? "H2" : "H1",
    };
  });
}

/** Ảnh overlay giả: cảnh đường phố tối + box/mask theo màu rủi ro. */
function overlay(risk: Risk, objects: ImageObject[]): string {
  const shapes = objects
    .map(({ bbox: [x, y, w, h], label, flag }) => {
      const c = flag === "suspect" ? RISK_COLOR.red : RISK_COLOR[risk === "red" ? "yellow" : "green"];
      return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="18" fill="${c}" opacity=".85"/>
        <rect x="${x - 4}" y="${y - 4}" width="${w + 8}" height="${h + 8}" fill="none" stroke="#fff" stroke-dasharray="6 5" stroke-width="2"/>
        <rect x="${x - 4}" y="${y - 30}" width="${label.length * 13 + 16}" height="24" fill="${c}"/>
        <text x="${x + 4}" y="${y - 12}" font-family="monospace" font-size="18" fill="#fff">${label}</text>`;
    })
    .join("");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"><rect width="1280" height="720" fill="#151b2b"/>
    <rect y="330" width="1280" height="390" fill="#0d1220"/><path d="M640 300 L1280 720 L0 720Z" fill="#2a303c"/>${shapes}</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

// ---------- Trạng thái ----------
interface MockBatch extends Omit<BatchDetail, "progress" | "risk_counts" | "sample_counts" | "image_count"> {
  images: MockImage[];
  runStartedAt: number | null;
  uploaded: Set<Kind>;
}

let loggedIn = true;
let cvat: CvatStatus = {
  connected: true,
  url: CVAT,
  cvat_username: "an.nguyen",
  token_last4: "wxyz",
  status: "ok",
  verified_at: "2026-12-08T09:05:00Z",
};
const user = { id: 1, email: "an@vi.du", display_name: "An" };
let nextId = 8;

function makeBatch(id: number, name: string, status: Status, count: number, split: string | null, baseline: boolean): MockBatch {
  const b: MockBatch = {
    id,
    name,
    status,
    split,
    invalid_count: id % 3,
    model_version: "v8",
    qc_model: "qc-8",
    error: null,
    baseline,
    baseline_half: baseline ? "H1" : null,
    cvat_tasks: [],
    created_at: new Date(Date.UTC(2026, 11, 4 + id, 9)).toISOString().replace(".000", ""),
    images: makeImages(id, count),
    runStartedAt: null,
    uploaded: new Set(),
  };
  if (reached(status, "in_cvat")) {
    b.cvat_tasks = makeTasks(b);
    b.cvat_project_url = `https://cvat.edufun.ai/projects/${id + 10}`;
  }
  return b;
}

const batches: MockBatch[] = [
  makeBatch(7, "lo-12-11", "ai_done", 36, null, false),
  makeBatch(6, "exp02-B", "results_pulled", 50, "experiment", true),
  makeBatch(5, "lo-12-09", "measured", 44, null, false),
  makeBatch(4, "lo-12-08", "validated", 40, null, false),
  makeBatch(3, "exp01", "measured", 50, "experiment", true),
  makeBatch(2, "lo-12-06", "in_cvat", 30, null, false),
  makeBatch(1, "thu-nghiem", "failed", 12, null, false),
];
batches[3].error = "Backend khởi động lại giữa chừng";

function requiredKinds(b: MockBatch): Kind[] {
  const kinds = (["red", "yellow", "green"] as Risk[])
    .filter((r) => b.images.some((i) => i.risk === r))
    .map((r) => `pilot_${r}` as Kind);
  return b.baseline ? [...kinds, "baseline"] : kinds;
}

function makeTasks(b: MockBatch, ids?: Partial<Record<Kind, number>>) {
  return requiredKinds(b).map((kind, i) => {
    const task = ids?.[kind] ?? 140 + b.id * 10 + i;
    return {
      kind,
      cvat_task_id: task,
      job_ids: [task * 2],
      url: `${CVAT}/tasks/${task}`,
      stage: i === 0 ? "validation" : "annotation",
      state: i === 0 ? "new" : "in progress",
    };
  });
}

/** Tiến độ chạy AI theo thời gian thực: ảnh xong dần, hết thì sang ai_done. */
function tick(b: MockBatch): number {
  if (b.status === "validated" || b.status === "failed") return 0;
  if (b.status !== "ai_running" || b.runStartedAt === null) return b.images.length;
  const done = Math.min(b.images.length, Math.floor((Date.now() - b.runStartedAt) / AI_MS_PER_IMAGE));
  if (done === b.images.length) b.status = "ai_done";
  return done;
}

function aiImages(b: MockBatch, done = tick(b)) {
  return reached(b.status, "ai_done") ? b.images : b.images.slice(0, done);
}

function summary(b: MockBatch): BatchSummary {
  const done = tick(b);
  const count = (risk: Risk, sampleOnly = false) =>
    aiImages(b, done).filter((i) => i.risk === risk && (!sampleOnly || i.in_review_sample)).length;
  return {
    id: b.id,
    name: b.name,
    status: b.status,
    split: b.split,
    image_count: b.images.length,
    risk_counts: { red: count("red"), yellow: count("yellow"), green: count("green") },
    created_at: b.created_at,
    baseline: b.baseline,
    baseline_half: b.baseline_half,
    review_count: aiImages(b, done).filter((i) => (!b.baseline || i.half !== b.baseline_half) && (i.risk === "red" || i.in_review_sample)).length,
  };
}

function detail(b: MockBatch): BatchDetail {
  const { images, runStartedAt, uploaded, ...rest } = b;
  const done = tick(b);
  const sample = (risk: Risk) => aiImages(b, done).filter((i) => i.risk === risk && i.in_review_sample).length;
  return {
    ...rest,
    ...summary(b),
    progress: { done, total: images.length },
    sample_counts: { yellow: sample("yellow"), green: sample("green") },
    risk_counts_pilot: {
      red: pilotImages(b, done).filter((i) => i.risk === "red").length,
      yellow: pilotImages(b, done).filter((i) => i.risk === "yellow").length,
      green: pilotImages(b, done).filter((i) => i.risk === "green").length,
    },
    baseline_image_count: b.baseline ? b.images.filter((i) => i.half === b.baseline_half).length : 0,
    cvat_server: b.cvat_tasks.length ? MOCK_SERVER : null,
  };
}

/** Ảnh lên task Pilot (batch thí nghiệm: trừ nửa Baseline). */
function pilotImages(b: MockBatch, done = tick(b)) {
  return aiImages(b, done).filter((i) => !b.baseline || i.half !== b.baseline_half);
}

function preflight(b: MockBatch): Preflight {
  const notAccepted = b.cvat_tasks.filter((t) => t.stage !== "acceptance");
  return {
    ok: true,
    errors: [],
    warnings: notAccepted.map((t) => ({ code: "job_not_accepted", kind: t.kind, text: `Task ${t.kind} chưa chuyển sang acceptance` })),
    checks: [
      { code: "files", passed: true, text: `Đủ nhãn cuối + log của ${b.cvat_tasks.length} task` },
      { code: "annotations", passed: true, text: "File nhãn cuối đọc được (COCO 1.0)" },
      { code: "events", passed: true, text: "Log có thao tác client" },
    ],
  };
}

function perImage(b: MockBatch): PerImageRow[] {
  return b.images.map((i, k) => {
    const baseline = !!b.baseline && i.half === b.baseline_half;
    const touched = baseline || i.in_review_sample || i.risk !== "green";
    const objects = i.objects.length;
    const seconds = touched ? Math.round(objects * (baseline ? 40 : i.risk === "red" ? 22 : 9) * (0.8 + (k % 5) / 10)) : 0;
    const clicks = touched ? Math.round(objects * (baseline ? 24 : 5)) : 0;
    return {
      image_id: i.id,
      file_name: i.file_name,
      half: i.half,
      branch: baseline ? "baseline" : "pilot",
      risk: baseline ? null : i.risk,
      in_review_sample: baseline ? null : i.in_review_sample,
      touched,
      annotators: touched ? ["A"] : [],
      seconds,
      clicks,
      objects,
      seconds_per_object: touched ? seconds / objects : null,
      clicks_per_object: touched ? clicks / objects : null,
      miou: 0.6 + ((k * 37) % 30) / 100,
      ai_vs_final: baseline ? null : { kept: objects - 1, edited: 1, deleted: 0, added: 0 },
    };
  });
}

function compare(b: MockBatch): Compare {
  const ref = batches.find((x) => x.baseline && x.status === "measured");
  return {
    batch_id: b.id,
    model_version: b.model_version,
    qc_model: b.qc_model,
    baseline_source: ref ? { kind: ref.id === b.id ? "this_batch" : "reference", batch_id: ref.id } : null,
    branches: {
      baseline: { miou: 0.71, clicks_per_object: 24.5, seconds_per_object: 41.2, objects: 380, annotators: ["A", "B"] },
      pilot: { miou: 0.74, clicks_per_object: 6.1, seconds_per_object: 14.8, objects: 392, annotators: ["A", "B"] },
    },
    time_saved_pct: 64.1,
    time_saved_pct_touched: 58.3,
    scope: b.baseline ? "experiment_single" : ref ? "normal_with_reference" : "normal_no_reference",
    warnings: b.baseline ? ["Một người làm cả hai nhánh trên hai nửa ảnh khác nhau – xem báo cáo gộp A + B."] : [],
    experiment_report: b.baseline ? "experiment_exp1" : null,
    cvat_server: MOCK_SERVER,
    pilot_by_risk: { red: { seconds_per_object: 22 }, yellow: { seconds_per_object: 9.5 }, green: { seconds_per_object: 3.1 } },
    per_class: {
      car: { baseline: 0.8, pilot: 0.82 },
      truck: { baseline: 0.66, pilot: 0.71 },
      bus: { baseline: 0.74, pilot: 0.77 },
      pedestrian: { baseline: 0.62, pilot: 0.6 },
      rider: { baseline: 0.41, pilot: 0.48 },
      bicycle: { baseline: 0.38, pilot: null },
    },
    ai_vs_final: {
      by_risk: {
        red: { objects_ai: 96, kept: 31, edited: 42, deleted: 23, added: 18, edit_rate: 0.68 },
        yellow: { objects_ai: 160, kept: 121, edited: 30, deleted: 9, added: 7, edit_rate: 0.24 },
        green: { objects_ai: 128, kept: 124, edited: 3, deleted: 1, added: 1, edit_rate: 0.03 },
      },
      green_sample_images: 4,
      green_sample_error_rate: 0,
      green_alert: false,
    },
    measured_at: "2026-12-11T15:00:00Z",
  };
}

const EXPERIMENTS: Record<string, unknown> = {
  qc_by_risk: {
    generated_at: "2026-12-08T08:00:00Z",
    model_version: "v8",
    qc_model: "qc-8",
    red: { miou: 0.52, images: 12 },
    yellow: { miou: 0.71, images: 20 },
    green: { miou: 0.86, images: 16 },
  },
  effort_curve: {
    generated_at: "2026-12-08T08:00:00Z",
    model_version: "v8",
    rule: [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100].map((p) => ({ review_pct: p, leak_pct: +(31 * (1 - p / 100) ** 1.2).toFixed(1) })),
    learned: [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100].map((p) => ({ review_pct: p, leak_pct: +(31 * (1 - p / 100) ** 2.4).toFixed(1) })),
  },
  oracle_box: {
    generated_at: "2026-12-08T08:00:00Z",
    model_version: "v8",
    pipeline_miou: 0.658,
    oracle_miou: 0.875,
    per_class: { car: { pipeline: 0.85, oracle: 0.92 }, rider: { pipeline: 0.35, oracle: 0.62 }, bus: { pipeline: 0.7, oracle: 0.88 } },
  },
  gold_v0_v1: {
    generated_at: "2026-12-12T02:59:25Z",
    model_version: "v13",
    split: "gold_calib+gold_report (test vàng 200 ảnh, chỉ chấm)",
    v0: { miou: 0.5286, hard_miou: 0.125, sam_oracle_miou: 0.8218 },
    v12: { miou: 0.6667, hard_miou: 0.2732, sam_oracle_miou: 0.8787, idd_miou: 0.6043, vn_miou: 0.5619 },
    v13: { miou: 0.6876, hard_miou: 0.2933, sam_oracle_miou: 0.8779, idd_miou: 0.6181, vn_miou: 0.5623 },
    active: "v13",
    active_sam: "sam_v13",
    active_qc: "qc-13",
    thresholds: { learned_red_below: 0.4561, learned_green_from: 0.5996 },
  },
  qc_calibration: {
    generated_at: "2026-12-08T08:00:00Z",
    model_version: "v8",
    qc_model: "qc-8",
    split: "seed",
    objects: 812,
    auc_cv: 0.79,
    red_below: 0.3729,
    green_from: 0.5076,
    features: ["box_mask_iou", "sam_score", "log_area", "suspect"],
  },
};

// ---------- Định tuyến ----------
const fail = (status: number, detail: string): never => {
  throw new ApiError(status, detail);
};

function findBatch(id: string | number): MockBatch {
  return batches.find((b) => b.id === Number(id)) ?? fail(404, `Không có batch ${id}`);
}

function findImage(id: string): MockImage {
  for (const b of batches) {
    const img = b.images.find((i) => i.id === Number(id));
    if (img && reached(b.status, "ai_done")) return img;
  }
  return fail(404, `Không có ảnh ${id}`);
}

function requireStatus(b: MockBatch, allowed: Status[]) {
  if (!allowed.includes(b.status)) fail(409, `Batch ${b.id} đang ở trạng thái ${b.status}, cần ${allowed.join(" hoặc ")}`);
}

function requireCvat() {
  if (!cvat.connected || cvat.status !== "ok") fail(409, "Chưa kết nối CVAT hoặc token đã hỏng – vào trang Kết nối CVAT");
}

const toItem = ({ batch_id, objects, half, ...item }: MockImage): ImageItem => {
  const b = batches.find((x) => x.id === batch_id);
  return { ...item, branch: b?.baseline && half === b.baseline_half ? "baseline" : "pilot" };
};

type Body = Record<string, unknown> | unknown[] | FormData | undefined;
type Route = [Method, RegExp, (m: string[], body: Body, q: URLSearchParams) => unknown];

const routes: Route[] = [
  ["GET", /^\/health$/, () => ({ status: "ok", contract_version: "1.2.0", allow_signup: true, cvat_allowed_hosts: ["cvat.edufun.ai", "app.cvat.ai"], cvat_servers: ["http://localhost:8080", "https://cvat.edufun.ai", "https://app.cvat.ai"] })],
  ["POST", /^\/auth\/(login|register)$/, () => ((loggedIn = true), { ...user, cvat } satisfies User)],
  ["POST", /^\/auth\/logout$/, () => void (loggedIn = false)],
  ["GET", /^\/auth\/me$/, () => ({ ...user, cvat })],
  ["GET", /^\/me\/cvat$/, () => cvat],
  [
    "PUT",
    /^\/me\/cvat$/,
    (_, body) => {
      const { url, token, username, password } = body as { url: string; token?: string; username?: string; password?: string };
      if (token !== undefined && token.length < 10) fail(422, "CVAT từ chối token – kiểm tra lại access token");
      if (token === undefined && (!username || !password || password.length < 4)) fail(422, `CVAT ${url} không chấp nhận tên đăng nhập “${username ?? ""}” với mật khẩu vừa nhập. CVAT không cho biết sai tên hay sai mật khẩu.`);
      const last4 = token ? token.slice(-4) : "m26w";
      cvat = { connected: true, url, cvat_username: username ?? "an.nguyen", token_last4: last4, status: "ok", verified_at: new Date().toISOString() };
      return cvat;
    },
  ],
  ["DELETE", /^\/me\/cvat$/, () => void (cvat = { connected: false, url: null, cvat_username: null, token_last4: null, status: null, verified_at: null })],
  ["GET", /^\/batches$/, () => batches.map(summary)],
  [
    "GET",
    /^\/me\/storage$/,
    () => {
      const list = batches.map((b) => ({
        id: b.id, name: b.name, status: b.status, created_at: b.created_at,
        image_count: b.images.length, bytes: b.images.length * 150_000, cover_url: null,
      }));
      return { storage: "s3", used_bytes: list.reduce((s, b) => s + b.bytes, 0), quota_bytes: 2048 * 1024 * 1024, batches: list };
    },
  ],
  [
    "DELETE",
    /^\/batches\/(\d+)$/,
    ([id]) => {
      const b = findBatch(id);
      if (b.status === "ai_running") fail(409, "Batch đang chạy AI – đợi chạy xong rồi xóa");
      batches.splice(batches.indexOf(b), 1);
    },
  ],
  [
    "POST",
    /^\/batches(\/upload)?$/,
    (_, body) => {
      const form = body instanceof FormData ? body : null;
      const json = (form ? {} : body) as { name: string; split?: string; baseline?: boolean };
      const name = form ? String(form.get("name")) : json.name;
      const count = form ? form.getAll("files").length : json.split === "experiment" ? 50 : 24;
      const baseline = form ? form.get("baseline") === "true" : (json.baseline ?? json.split === "experiment");
      const b = makeBatch(nextId++, name, "validated", count, json.split ?? null, baseline);
      b.created_at = new Date().toISOString();
      batches.unshift(b);
      return detail(b);
    },
  ],
  ["GET", /^\/batches\/(\d+)$/, ([id]) => detail(findBatch(id))],
  [
    "GET",
    /^\/batches\/(\d+)\/gates$/,
    ([id]) => {
      const b = findBatch(id);
      const rc = summary(b).risk_counts;
      const aiDone = reached(b.status, "ai_done");
      const inCvat = reached(b.status, "in_cvat");
      const measured = b.status === "measured";
      const gateBC = b.status === "ai_running" ? "running" : aiDone ? "done" : b.status === "failed" ? "failed" : "pending";
      const gateD = measured ? "done" : inCvat ? "running" : "pending";
      const sy = b.images.filter((i) => i.risk === "yellow" && i.in_review_sample).length;
      const sg = b.images.filter((i) => i.risk === "green" && i.in_review_sample).length;
      const boxKept = b.images.reduce((s, i) => s + i.objects.length, 0);
      const boxDet = Math.round(boxKept * 1.12);
      const boxSus = b.images.reduce((s, i) => s + i.objects.filter((o) => o.flag === "suspect").length, 0);
      return {
        batch_id: b.id,
        batch_status: b.status,
        gates: {
          A: { status: b.status === "created" ? "pending" : "done", valid: b.images.length, invalid: b.invalid_count, by_reason: b.invalid_count ? { blurry: b.invalid_count } : {} },
          B: {
            status: gateBC,
            boxes_detected: aiDone ? boxDet : null,
            boxes_kept: aiDone ? boxKept : null,
            boxes_suspect: aiDone ? boxSus : null,
            dropped: aiDone ? boxDet - boxKept : null,
            dropped_by_reason: null,
            rules: { nms_iou: 0.6, min_area_ratio: 0.0002, suspect_below: 0.3, cross_class_iou: 0.7 },
          },
          C: {
            status: gateBC,
            qc_mode: aiDone ? "learned" : null,
            qc_model: b.qc_model,
            thresholds: { red_below: 0.3729, green_from: 0.5076, sample_yellow: 0.2, sample_green: 0.05 },
            counts: aiDone ? rc : { red: 0, yellow: 0, green: 0 },
            sample: aiDone ? { red: rc.red, yellow: sy, green: sg } : { red: 0, yellow: 0, green: 0 },
            errors: 0,
          },
          D: {
            status: gateD,
            required_images: rc.red + sy + sg,
            jobs: { total: b.cvat_tasks.length, in_validation: inCvat && !measured ? 1 : 0, accepted: measured ? b.cvat_tasks.length : inCvat ? Math.max(0, b.cvat_tasks.length - 1) : 0 },
            measured,
            green_sample_images: measured ? sg : null,
            green_sample_error_rate: measured ? 0 : null,
            green_alert: false,
            escalated_all_green: false,
            edit_rate_by_risk: measured ? { red: 0.68, yellow: 0.24, green: 0.03 } : null,
          },
        },
      };
    },
  ],
  [
    "GET",
    /^\/batches\/(\d+)\/invalid$/,
    ([id]) =>
      Array.from({ length: findBatch(id).invalid_count }, (_, i) => ({
        file_name: `c0a1e7f3-77de${i}.${i ? "bmp" : "jpg"}`,
        reason: ["blurry", "wrong_format", "test_leak"][i % 3],
      })),
  ],
  [
    "POST",
    /^\/batches\/(\d+)\/run$/,
    ([id]) => {
      const b = findBatch(id);
      requireStatus(b, ["validated", "failed"]);
      Object.assign(b, { status: "ai_running", runStartedAt: Date.now(), error: null });
      return { batch_id: b.id, status: b.status };
    },
  ],
  [
    "GET",
    /^\/batches\/(\d+)\/images$/,
    ([id], _, q) => {
      const b = findBatch(id);
      if (!reached(b.status, "ai_done")) fail(409, `Batch ${b.id} chưa chạy AI xong`);
      const page = Number(q.get("page") ?? 1);
      const size = Number(q.get("size") ?? 24);
      const changedParam = q.get("changed");
      const list = b.images
        .filter(
          (i) =>
            (!q.get("risk") || i.risk === q.get("risk")) &&
            (!q.get("sample") || i.in_review_sample) &&
            (changedParam === null || (b.status === "measured" && String(Boolean(i.changed)) === changedParam)),
        )
        .sort((x, y) => x.qc_score - y.qc_score)
        .map((i) => ({ ...toItem(i), changed: b.status === "measured" ? Boolean(i.changed) : null }));
      return { total: list.length, page, size, items: list.slice((page - 1) * size, page * size) };
    },
  ],
  ["GET", /^\/images\/(\d+)$/, ([id]) => {
    const img = findImage(id);
    const b = findBatch(img.batch_id);
    const edited = img.changed ? Math.min(2, img.objects.length) : 0;
    const kept = Math.max(0, img.objects.length - edited);
    return {
      id: Number(id),
      batch_id: img.batch_id,
      file_name: img.file_name,
      width: 1280,
      height: 720,
      risk: img.risk,
      qc_score: img.qc_score,
      qc_mode: "learned",
      objects: img.objects,
      ai_vs_final: b.status === "measured" ? { kept, edited, deleted: 0, added: img.risk === "red" ? 1 : 0, changed: Boolean(img.changed) } : null,
    } satisfies ImageDetail;
  }],
  ["GET", /^\/images\/(\d+)\/overlay$/, ([id]) => {
    const img = findImage(id);
    return overlay(img.risk, img.objects);
  }],
  ["GET", /^\/images\/(\d+)\/original$/, ([id]) => {
    const img = findImage(id);
    return overlay(img.risk, []);
  }],
  [
    "GET",
    /^\/images\/(\d+)\/cvat-url$/,
    ([id], _, q) => {
      const img = findImage(id);
      const b = findBatch(img.batch_id);
      if (!reached(b.status, "in_cvat")) fail(409, `Batch ${b.id} chưa lên CVAT`);
      const branch = q.get("branch") ?? "pilot";
      const onBaseline = b.baseline && img.half === b.baseline_half;
      if ((branch === "baseline") !== onBaseline) fail(404, `Ảnh không có trong task ${branch}`);
      const task = b.cvat_tasks.find((t) => t.kind === (branch === "baseline" ? "baseline" : `pilot_${img.risk}`));
      return { url: `${CVAT}/tasks/${task?.cvat_task_id}/jobs/${task?.job_ids[0]}?frame=${img.id % 1000}` };
    },
  ],
  [
    "POST",
    /^\/batches\/(\d+)\/cvat\/push$/,
    ([id]) => {
      const b = findBatch(id);
      requireStatus(b, ["ai_done"]);
      requireCvat();
      Object.assign(b, { status: "in_cvat", cvat_tasks: makeTasks(b) });
      return { batch_id: b.id, status: b.status };
    },
  ],
  [
    "PUT",
    /^\/batches\/(\d+)\/cvat\/tasks$/,
    ([id], body) => {
      const b = findBatch(id);
      requireStatus(b, ["ai_done"]);
      requireCvat();
      const items = body as { kind: Kind; cvat_task_id: number }[];
      const ids = Object.fromEntries(items.map((i) => [i.kind, i.cvat_task_id]));
      const missing = requiredKinds(b).filter((k) => !(k in ids));
      if (missing.length) fail(422, `Thiếu task cho: ${missing.join(", ")}`);
      Object.assign(b, { status: "in_cvat", cvat_tasks: makeTasks(b, ids) });
      return { batch_id: b.id, status: b.status };
    },
  ],
  [
    "POST",
    /^\/batches\/(\d+)\/cvat\/pull$/,
    ([id]) => {
      const b = findBatch(id);
      requireStatus(b, ["in_cvat", "results_pulled", "measured"]);
      if (b.status === "in_cvat") b.status = "results_pulled";
      return { batch_id: b.id, status: b.status };
    },
  ],
  [
    "POST",
    /^\/batches\/(\d+)\/cvat\/upload$/,
    ([id], body) => {
      const b = findBatch(id);
      requireStatus(b, ["in_cvat", "results_pulled", "measured"]);
      b.uploaded.add((body as FormData).get("kind") as Kind);
      if (b.status === "in_cvat" && requiredKinds(b).every((k) => b.uploaded.has(k))) b.status = "results_pulled";
      return { batch_id: b.id, status: b.status, uploaded_kinds: [...b.uploaded] };
    },
  ],
  [
    "POST",
    /^\/batches\/(\d+)\/measure$/,
    ([id]) => {
      const b = findBatch(id);
      requireStatus(b, ["results_pulled", "measured"]);
      b.status = "measured";
      return { batch_id: b.id, status: b.status };
    },
  ],
  [
    "GET",
    /^\/metrics\/compare$/,
    (_, __, q) => {
      const b = findBatch(q.get("batch_id") ?? 0);
      if (b.status !== "measured") fail(409, `Batch ${b.id} chưa đo`);
      return compare(b);
    },
  ],
  ["GET", /^\/batches\/(\d+)\/measure\/preflight$/, ([id]) => {
    const b = findBatch(id);
    if (!reached(b.status, "results_pulled")) fail(409, `Batch ${b.id} chưa lấy kết quả`);
    return preflight(b);
  }],
  ["GET", /^\/metrics\/per_image$/, (_, __, q) => perImage(findBatch(q.get("batch_id") ?? 0))],
  [
    "GET",
    /^\/metrics\/history$/,
    () =>
      batches
        .filter((b) => b.status === "measured")
        .sort((a, b) => a.id - b.id)
        .map((b, k) => ({
          batch_id: b.id,
          name: b.name,
          measured_at: b.created_at,
          baseline: b.baseline,
          time_saved_pct: 58 + k * 6,
          miou_pilot: 0.71 + k * 0.03,
          clicks_per_object_pilot: 7.2 - k * 1.1,
          seconds_per_object_pilot: 16.5 - k * 1.7,
          review_share: 0.36 - k * 0.04,
        })),
  ],
  ["GET", /^\/experiments\/(\w+)$/, ([name]) => EXPERIMENTS[name] ?? fail(404, `Chưa có ${name}`)],
  [
    "GET",
    /^\/models$/,
    () => [
      { name: "v0", kind: "detector", active: false, metrics: { miou: 0.5286, hard_miou: 0.125 } },
      { name: "v12", kind: "detector", active: false, metrics: { miou: 0.6667, vn_miou: 0.5619 } },
      { name: "v13", kind: "detector", active: true, metrics: { miou: 0.6876, vn_miou: 0.5623 } },
      { name: "qc-12", kind: "qc", active: false, metrics: { auc_cv: 0.8571, objects: 141356 } },
      { name: "qc-13", kind: "qc", active: true, metrics: { auc_cv: 0.8504, objects: 38427, n_features: 6 } },
    ],
  ],
];

const PUBLIC = new Set(["/health", "/auth/login", "/auth/register"]);

export async function handle<T>(method: Method, url: string, body: unknown): Promise<T> {
  await new Promise((r) => setTimeout(r, 120));
  const [path, query = ""] = url.split("?");
  if (!loggedIn && !PUBLIC.has(path)) fail(401, "Chưa đăng nhập");
  for (const [m, re, fn] of routes) {
    const match = m === method ? re.exec(path) : null;
    if (match) return structuredClone(fn(match.slice(1), body as Body, new URLSearchParams(query))) as T;
  }
  return fail(404, `Mock chưa có ${method} ${path}`);
}
