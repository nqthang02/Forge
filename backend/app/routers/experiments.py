"""Endpoint 17 (file kết quả thí nghiệm của Pipeline), 18 (phiên bản model). Cần đăng nhập."""
from __future__ import annotations

import json
import re

from fastapi import APIRouter

from app.auth import CurrentUser
from app.config import get_settings
from app.db import repo_models
from app.db.session import Conn
from app.errors import NotFound
from app.schemas import ModelOut

router = APIRouter(tags=["experiments"])

# Danh sách trắng (SRS FR-B11) – không nhận tên tự do để tránh đọc file ngoài thư mục
NAMES = {"qc_by_risk", "effort_curve", "oracle_box", "gold_v0_v1", "qc_calibration"}
COMPARE = re.compile(r"^compare_\d+$")
EXPERIMENT = re.compile(r"^experiment_[a-z0-9_]{1,40}$")  # báo cáo gộp A + B (scripts/report_experiment)


@router.get("/experiments/{name}")
def experiment(name: str, user: CurrentUser) -> dict:
    if name not in NAMES and not COMPARE.match(name) and not EXPERIMENT.match(name):
        raise NotFound(f"Không có kết quả {name}")
    p = get_settings().repo_root / "experiments" / "results" / f"{name}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise NotFound(f"Không có kết quả {name}") from None


@router.get("/models", response_model=list[ModelOut])
def models(user: CurrentUser, conn: Conn):
    return repo_models.list_all(conn)
