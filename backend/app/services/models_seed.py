"""Đồng bộ bảng model_versions với file model trên đĩa khi khởi động (SRS FR-B13)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from m26pipeline import config as pcfg

from app.config import get_settings


def _gold() -> dict:
    p = get_settings().repo_root / "experiments" / "results" / "gold_v0_v1.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _num(name: str) -> int:
    m = re.search(r"(\d+)$", name)
    return int(m.group(1)) if m else 0


def seed_models(conn) -> None:
    gold = _gold()
    detectors = {"v0": Path(pcfg.PRETRAINED_DIR) / "yolov8s-worldv2-bdd8.pt"}
    for p in sorted(Path(pcfg.FINETUNED_DIR).glob("v*.pt")):
        detectors[p.stem] = p
    qcs = {p.stem: p for p in sorted(Path(pcfg.QC_MODELS_DIR).glob("qc-*.joblib"))}
    active_det = gold.get("active") if gold.get("active") in detectors else "v0"
    active_qc = max(qcs, key=_num) if qcs else None
    rows = [(n, "detector", str(p), gold.get(n, {}) if isinstance(gold.get(n), dict) else {}, n == active_det)
            for n, p in detectors.items()]
    rows += [(n, "qc", str(p), {}, n == active_qc) for n, p in qcs.items()]
    for name, kind, path, metrics, active in rows:
        conn.execute(
            """insert into model_versions (name, kind, path, metrics, active) values (%s, %s, %s, %s, %s)
               on conflict (name) do update set kind = excluded.kind, path = excluded.path,
                 metrics = excluded.metrics, active = excluded.active""",
            (name, kind, path, json.dumps(metrics), active),
        )
    if not conn.autocommit:
        conn.commit()
