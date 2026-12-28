"""Đồng bộ bảng model_versions với file model trên đĩa khi khởi động (SRS FR-B13).

Pipeline quyết định bộ model đang dùng qua experiments/results/gold_v0_v1.json (yêu cầu Pipeline 08/12, việc 3):
    "active": "v8", "active_sam": "sam_v8", "active_qc": "qc-8", "v0": {...metrics}, "v8": {...}
- Detector vN chỉ HỢP LỆ khi có đủ bộ: models/finetuned/vN.pt + models/finetuned/sam_vN/sam2.1_t.pt
  (v0 = YOLO-World gốc + SAM2 gốc, luôn hợp lệ). File lẻ (v1cpu.pt, smoke_*…) không được liệt kê.
- Detector active = gold["active"] nếu hợp lệ, ngược lại v0.
- QC active = gold["active_qc"] nếu có file models/qc/<tên>.joblib; không lấy "số lớn nhất".
- Model không còn trên đĩa / không hợp lệ: giữ dòng cũ (batch cũ còn tham chiếu) nhưng active = false.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from m26pipeline import config as pcfg

from app.config import get_settings

log = logging.getLogger("m26.models")


def _gold() -> dict:
    p = get_settings().repo_root / "experiments" / "results" / "gold_v0_v1.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _sam_file(version: str) -> Path:
    """Decoder SAM2 đi cùng detector (ủy quyền trực tiếp cho sam_path để hỗ trợ cả sam2.1_t.pt lẫn sam2.1_s.pt)."""
    from m26pipeline.training.sam_finetune import sam_path

    return sam_path(version)


def detectors() -> dict[str, Path]:
    """Detector hợp lệ: tên → file YOLO-World."""
    out = {"v0": Path(pcfg.PRETRAINED_DIR) / "yolov8s-worldv2-bdd8.pt"}
    for p in sorted(Path(pcfg.FINETUNED_DIR).glob("v*.pt")):
        if _sam_file(p.stem).is_file():
            out[p.stem] = p
        else:
            log.info("Bỏ qua detector %s: thiếu decoder SAM2 %s", p.stem, _sam_file(p.stem))
    return out


def seed_models(conn) -> None:
    gold = _gold()
    dets = detectors()
    qcs = {p.stem: p for p in sorted(Path(pcfg.QC_MODELS_DIR).glob("qc-*.joblib"))}
    active_det = gold.get("active") if gold.get("active") in dets else "v0"
    if gold.get("active") and gold["active"] != active_det:
        log.warning("gold_v0_v1.json chọn %s nhưng thiếu file %s.pt hoặc sam_%s/ → dùng v0",
                    gold["active"], gold["active"], gold["active"])
    if gold.get("active_sam") and gold["active_sam"] != f"sam_{active_det}" and active_det != "v0":
        log.warning("active_sam=%s không khớp detector %s – Backend dùng sam_%s", gold["active_sam"], active_det, active_det)
    active_qc = gold.get("active_qc") if gold.get("active_qc") in qcs else None
    if gold.get("active_qc") and active_qc is None:
        log.warning("gold_v0_v1.json chọn QC %s nhưng không có models/qc/%s.joblib → Cổng C theo luật", *[gold["active_qc"]] * 2)

    def metrics(n: str) -> dict:
        return gold.get(n) if isinstance(gold.get(n), dict) else {}

    rows = [(n, "detector", str(p), metrics(n), n == active_det) for n, p in dets.items()]
    rows += [(n, "qc", str(p), metrics(n), n == active_qc) for n, p in qcs.items()]

    # DB có thể DÙNG CHUNG (Postgres cloud) cho nhiều máy host. Máy này thiếu file của bộ model gold chọn
    # → KHÔNG hạ model active của cả nhóm; chỉ thêm tên model mới (active=false). Lúc tạo batch, máy thiếu file
    # tự dùng bản tốt nhất nó có (local_choice) mà không ghi gì vào DB.
    local_ok = active_det == (gold.get("active") or active_det) and active_qc == gold.get("active_qc")
    has_active = conn.execute("select 1 from model_versions where active and kind = 'detector' limit 1").fetchone()
    if not local_ok and has_active:
        log.warning("Máy này thiếu file của bộ model %s/%s → giữ nguyên model active trong DB (DB dùng chung)",
                    gold.get("active"), gold.get("active_qc"))
        for name, kind, path, m, _ in rows:
            conn.execute(
                """insert into model_versions (name, kind, path, metrics, active) values (%s, %s, %s, %s, false)
                   on conflict (name) do update set metrics = excluded.metrics""",
                (name, kind, path, json.dumps(m)),
            )
        if not conn.autocommit:
            conn.commit()
        return
    conn.execute("update model_versions set active = false where active")
    for name, kind, path, m, active in rows:
        conn.execute(
            """insert into model_versions (name, kind, path, metrics, active) values (%s, %s, %s, %s, %s)
               on conflict (name) do update set kind = excluded.kind, path = excluded.path,
                 metrics = excluded.metrics, active = excluded.active""",
            (name, kind, path, json.dumps(m), active),
        )
    if not conn.autocommit:
        conn.commit()


def local_choice(det_name: str | None, qc_name: str | None) -> tuple[str, str | None]:
    """Bộ model máy NÀY chạy được cho batch mới: giữ model active của DB nếu máy có file; thiếu thì dùng bản
    gold chọn nếu có file, cuối cùng v0. QC thiếu file → None (Cổng C theo luật). Không ghi DB."""
    dets = detectors()
    qcs = {p.stem for p in Path(pcfg.QC_MODELS_DIR).glob("qc-*.joblib")}
    det = det_name if det_name in dets else None
    if det is None:
        g = _gold()
        det = g.get("active") if g.get("active") in dets else "v0"
        log.warning("Máy này thiếu file model %s → batch mới dùng %s", det_name, det)
    qc = qc_name if qc_name in qcs else None
    if qc_name and qc is None:
        log.warning("Máy này thiếu models/qc/%s.joblib → Cổng C theo luật", qc_name)
    return det, qc
