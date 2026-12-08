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
    """Decoder SAM2 đi cùng detector (cùng quy ước với m26pipeline.training.sam_finetune.sam_path)."""
    import m26pipeline

    name = m26pipeline.load_config()["segment"]["model"]
    return Path(pcfg.PRETRAINED_DIR) / name if version == "v0" else Path(pcfg.FINETUNED_DIR) / f"sam_{version}" / name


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
