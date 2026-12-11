"""Model Pydantic cho đầu vào/đầu ra API – hợp đồng H2 (SRS 6.3, file mẫu backend/api-examples/)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field, PlainSerializer, SecretStr, field_validator, model_validator

from m26pipeline import SPLITS

Status = Literal["created", "validated", "ai_running", "ai_done", "in_cvat", "results_pulled", "measured", "failed"]
Risk = Literal["red", "yellow", "green"]
Kind = Literal["pilot_red", "pilot_yellow", "pilot_green", "baseline"]
Branch = Literal["pilot", "baseline"]
# experiment | gold_calib | gold_report | train (+ gold_hard: test lớp khó, chỉ để chấm điểm – yêu cầu Pipeline 08/12)
SplitName = Literal[tuple(dict.fromkeys((*SPLITS, "gold_hard")))]

# Thời gian luôn trả ISO 8601 UTC dạng 2026-12-08T09:00:00Z (SRS 6.3)
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda d: d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), return_type=str),
]

KINDS: tuple[str, ...] = ("pilot_red", "pilot_yellow", "pilot_green", "baseline")
STATUSES: tuple[str, ...] = Status.__args__


# ---------- 1 ----------
class Health(BaseModel):
    status: str
    contract_version: str
    allow_signup: bool
    cvat_allowed_hosts: list[str]
    cvat_servers: list[str]  # URL đầy đủ (kể cả http://localhost:8080 khi bật CVAT local)


# ---------- 2–5: batch ----------
class BatchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    image_dir: str | None = None
    split: SplitName | None = None
    # SRS 2.5: batch thí nghiệm – nửa baseline_half làm Baseline, nửa còn lại làm Pilot.
    # None → mặc định bật khi split = experiment.
    baseline: bool | None = None
    baseline_half: Literal["H1", "H2"] = "H1"

    @model_validator(mode="after")
    def _one_source(self) -> "BatchCreate":
        if (self.image_dir is None) == (self.split is None):
            raise ValueError("Cần đúng một trong hai: image_dir hoặc split")
        return self


class Progress(BaseModel):
    done: int
    total: int


class RiskCounts(BaseModel):
    red: int = 0
    yellow: int = 0
    green: int = 0


class SampleCounts(BaseModel):
    yellow: int = 0
    green: int = 0


class CvatTaskOut(BaseModel):
    kind: Kind
    cvat_task_id: int
    job_ids: list[int]
    url: str
    stage: str | None = None
    state: str | None = None


class BatchSummary(BaseModel):
    id: int
    name: str
    status: Status
    split: str | None
    image_count: int
    risk_counts: RiskCounts
    created_at: UtcDatetime


class BatchDetail(BaseModel):
    id: int
    name: str
    status: Status
    split: str | None
    progress: Progress
    image_count: int
    invalid_count: int
    risk_counts: RiskCounts
    sample_counts: SampleCounts
    model_version: str
    qc_model: str | None
    error: str | None
    baseline: bool
    baseline_half: Literal["H1", "H2"] | None
    escalated_all_green: bool = False  # sau khi Đo: báo động Xanh → trang Phân loại cảnh báo, lọc "cần duyệt" gồm mọi ảnh Xanh
    cvat_project_url: str | None = None  # project CVAT mang tên batch, chứa các task Đỏ/Vàng/Xanh (+ Baseline)
    cvat_tasks: list[CvatTaskOut]
    created_at: UtcDatetime


class InvalidImage(BaseModel):
    file_name: str
    reason: str


class StatusOut(BaseModel):
    """Phản hồi của các nút hành động (6, 11–15)."""

    batch_id: int
    status: Status


class UploadOut(StatusOut):
    uploaded_kinds: list[Kind]


# ---------- 7–9: ảnh ----------
class ImageItem(BaseModel):
    id: int
    file_name: str
    risk: Risk
    qc_score: float
    reasons: list[str]
    object_count: int
    night: bool
    in_review_sample: bool
    changed: bool | None = None
    overlay_url: str


class ImagePage(BaseModel):
    total: int
    page: int
    size: int
    items: list[ImageItem]


class ObjectOut(BaseModel):
    id: int
    label: str
    bbox: list[float]
    score: float
    flag: Literal["ok", "suspect"]
    source: Literal["detected", "recovered"]
    sam_score: float
    box_mask_iou: float
    p_wrong: float | None


class ImageAiFinalOut(BaseModel):
    kept: int
    edited: int
    deleted: int
    added: int
    changed: bool


class ImageDetail(BaseModel):
    id: int
    batch_id: int
    file_name: str
    width: int
    height: int
    risk: Risk
    qc_score: float
    qc_mode: Literal["learned", "rule"]
    objects: list[ObjectOut]
    ai_vs_final: ImageAiFinalOut | None = None


# ---------- 10–14: CVAT ----------
class CvatUrl(BaseModel):
    url: str


class ManualTask(BaseModel):
    kind: Kind
    cvat_task_id: int = Field(gt=0)


# ---------- 16: so sánh ----------
class BranchMetrics(BaseModel):
    miou: float | None
    clicks_per_object: float | None
    seconds_per_object: float | None
    objects: int
    annotators: list[str]


class RiskTime(BaseModel):
    seconds_per_object: float | None


class BaselineSource(BaseModel):
    kind: Literal["this_batch", "reference"]
    batch_id: int


class AiFinalCounts(BaseModel):
    objects_ai: int
    kept: int
    edited: int
    deleted: int
    added: int
    edit_rate: float | None


class AiVsFinal(BaseModel):
    by_risk: dict[Risk, AiFinalCounts]
    green_sample_images: int
    green_sample_error_rate: float | None
    green_alert: bool
    escalated_all_green: bool = False  # Cổng D: lỗi mẫu Xanh > ngưỡng → duyệt toàn bộ ảnh Xanh
    approx: bool = False  # true = Pipeline giả, so bằng IoU box (không phải mask)


class Compare(BaseModel):
    batch_id: int
    model_version: str
    qc_model: str | None
    baseline_source: BaselineSource | None
    branches: dict[Branch, BranchMetrics | None]
    time_saved_pct: float | None
    pilot_by_risk: dict[Risk, RiskTime]
    per_class: dict[str, dict[Branch, float | None]]
    ai_vs_final: AiVsFinal | None
    measured_at: UtcDatetime


# ---------- 18 ----------
class ModelOut(BaseModel):
    name: str
    kind: Literal["detector", "qc"]
    active: bool
    metrics: dict


# ---------- 19–25: tài khoản + kết nối CVAT (SRS 2.5) ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(default="", max_length=60)

    @field_validator("email", mode="before")
    @classmethod
    def _norm_email(cls, v):
        return v.strip().lower() if isinstance(v, str) else v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def _norm_email(cls, v):
        return v.strip().lower() if isinstance(v, str) else v


class CvatStatusOut(BaseModel):
    connected: bool
    url: str | None
    cvat_username: str | None
    token_last4: str | None
    status: Literal["ok", "invalid"] | None
    verified_at: UtcDatetime | None


class UserOut(BaseModel):
    id: int
    email: str
    display_name: str
    cvat: CvatStatusOut


class CvatConnectIn(BaseModel):
    """Hai cách nối: (a) access token, hoặc (b) tài khoản + mật khẩu CVAT – Backend tự tạo access token
    rồi bỏ mật khẩu ngay (không lưu, không log)."""
    url: str = Field(min_length=8, max_length=200)
    token: SecretStr | None = Field(default=None, min_length=10, max_length=300)
    username: str | None = Field(default=None, min_length=1, max_length=150)
    password: SecretStr | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def _one_way(self) -> "CvatConnectIn":
        by_login = self.username is not None or self.password is not None
        if (self.token is None) == (not by_login):
            raise ValueError("Cần đúng một cách: token, hoặc username + password")
        if by_login and (not self.username or self.password is None):
            raise ValueError("Cần cả username và password")
        return self


# ---------- 27: cổng kiểm tra (UX-03) ----------
GateStatus = Literal["pending", "running", "done", "failed"]


class GateA(BaseModel):
    status: GateStatus
    valid: int
    invalid: int
    by_reason: dict[str, int]


class GateB(BaseModel):
    status: GateStatus
    boxes_detected: int | None
    boxes_kept: int | None
    boxes_suspect: int | None
    dropped: int | None
    dropped_by_reason: dict[str, int] | None
    rules: dict[str, float]


class GateC(BaseModel):
    status: GateStatus
    qc_mode: Literal["learned", "rule"] | None
    qc_model: str | None
    thresholds: dict[str, float]
    counts: RiskCounts
    sample: RiskCounts
    errors: int


class GateDJobs(BaseModel):
    total: int
    in_validation: int
    accepted: int


class GateD(BaseModel):
    status: GateStatus
    required_images: int
    jobs: GateDJobs
    measured: bool
    green_sample_images: int | None
    green_sample_error_rate: float | None
    green_alert: bool
    escalated_all_green: bool
    edit_rate_by_risk: dict[Risk, float | None] | None


class GatesMap(BaseModel):
    A: GateA
    B: GateB
    C: GateC
    D: GateD


class GatesOut(BaseModel):
    batch_id: int
    batch_status: Status
    gates: GatesMap
