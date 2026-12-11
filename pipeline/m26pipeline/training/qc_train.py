"""Phần 5 (C-10, C-11, C-13): logic train model chấm nhãn, đường công sức – sai sót, kho phản hồi.

Nhãn đúng/sai của một mask AI: IoU giữa mask và VÙNG GT CÙNG LỚP nằm trong box (nới 10%).
Cách này đúng cả khi GT là instance thật lẫn khi GT là "vùng liền nhau" dựng từ semantic
(hai xe chạm nhau bị gộp không làm mask đúng bị coi là sai).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from m26pipeline.config import QC_MODELS_DIR
from m26pipeline.metrics.miou import _class_masks, _index
from m26pipeline.qc.qc_masks import extract_features, features
from m26pipeline.types import CLASSES, RLE, MaskResult
from m26pipeline.utils.rle import rle_string_to_mask

BOX_PAD = 0.10


def gt_class_masks(gt_coco: dict) -> dict[str, tuple[dict[str, np.ndarray], np.ndarray]]:
    """{file_name: ({lớp: hợp mask GT}, mask crowd)}."""
    gt = _index(gt_coco)
    out = {}
    for name, im in gt["_by_name"].items():
        out[name] = _class_masks(gt, im, int(im["height"]), int(im["width"]))
    return out


def mask_vs_gt_iou(m: MaskResult, gt_masks: dict[str, np.ndarray], crowd: np.ndarray) -> float:
    """IoU của mask AI với vùng GT cùng lớp trong box nới BOX_PAD (bỏ vùng crowd)."""
    h, w = m.mask.size
    pred = rle_string_to_mask(m.mask.size, m.mask.counts)
    x, y, bw, bh = m.bbox
    px, py = bw * BOX_PAD, bh * BOX_PAD
    x0, y0 = max(0, int(x - px)), max(0, int(y - py))
    x1, y1 = min(w, int(np.ceil(x + bw + px))), min(h, int(np.ceil(y + bh + py)))
    region = np.zeros((h, w), bool)
    region[y0:y1, x0:x1] = True
    g = gt_masks.get(m.label, np.zeros((h, w), bool)) & region & ~crowd
    p = pred & ~crowd
    union = int((g | p).sum())
    return int((g & p).sum()) / union if union else 0.0


def label_objects(
    results: list[dict], gt_coco: dict, wrong_iou: float, n_features: int = 4
) -> tuple[list[dict], np.ndarray, np.ndarray]:
    """results: list {"image", "objects": [MaskResult dict]} (đầu ra p2). Trả (thông tin object, X, y).

    n_features: 4 (mặc định, qc-1..qc-12) hoặc 6 (qc-13: thêm class_id + neighbor_iou).
    """
    gts = gt_class_masks(gt_coco)
    info, X, y = [], [], []
    for item in results:
        if item["image"] not in gts:
            continue
        gm, crowd = gts[item["image"]]
        ms = [MaskResult(**{**o, "mask": RLE(**o["mask"])}) for o in item["objects"]]
        feats = extract_features(ms, n_features=n_features)
        for m, f in zip(ms, feats):
            iou = mask_vs_gt_iou(m, gm, crowd)
            info.append({"image": item["image"], "label": m.label, "iou_gt": round(iou, 4)})
            X.append(f)
            y.append(1 if iou < wrong_iou else 0)
    return info, np.array(X, dtype=float).reshape(-1, n_features), np.array(y, dtype=int)


def train_qc(X: np.ndarray, y: np.ndarray, name: str = "qc-1", folds: int = 5) -> dict:
    """Hồi quy logistic (cân bằng lớp), AUC cross-validation, lưu models/qc/<name>.joblib. Trả thông số.

    Nếu X có 6 cột (qc-13: 4 đặc trưng cơ bản + class_id + neighbor_iou), tự động OneHotEncode cột class_id
    (cột 4) và chuẩn hóa 5 cột số còn lại để mô hình học ngưỡng riêng cho từng lớp (xe máy/rider/ô tô…).
    """
    import joblib
    from sklearn.compose import ColumnTransformer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    if len(set(y.tolist())) < 2:
        raise ValueError("Cần cả object đúng lẫn sai để train model chấm nhãn")
    n_feat = int(X.shape[1])
    if n_feat >= 6:
        num_cols = [c for c in range(n_feat) if c != 4]
        pre = ColumnTransformer(
            transformers=[
                ("num", StandardScaler(), num_cols),
                ("cls", OneHotEncoder(categories=[list(range(len(CLASSES)))], handle_unknown="ignore"), [4]),
            ]
        )
        model = make_pipeline(pre, LogisticRegression(class_weight="balanced", max_iter=1000))
    else:
        model = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000))
    k = min(folds, int(np.bincount(y).min()))
    cv_prob = cross_val_predict(model, X, y, cv=StratifiedKFold(k, shuffle=True, random_state=42),
                                method="predict_proba")[:, 1] if k >= 2 else None
    model.fit(X, y)
    QC_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, QC_MODELS_DIR / f"{name}.joblib")
    return {
        "qc_model": name, "n_features": n_feat, "objects": int(len(y)), "wrong_rate": round(float(y.mean()), 4),
        "auc_cv": round(float(roc_auc_score(y, cv_prob)), 4) if cv_prob is not None else None,
        "cv_folds": k, "cv_prob": cv_prob.tolist() if cv_prob is not None else None,
    }


def rule_p_wrong(X: np.ndarray) -> np.ndarray:
    """Xấp xỉ rule chỉ từ đặc trưng (không có ảnh) – CHỈ dùng trong test. Đường rule của báo cáo
    lấy p_wrong thật từ qc_masks (có small/night/recovered), xem p5 effort-curve."""
    return np.clip(1 - (0.5 * X[:, 0] + 0.5 * X[:, 1]) + 0.15 * X[:, 3], 0, 1)


def effort_curve(p_wrong: np.ndarray, y: np.ndarray, steps: int = 10) -> list[dict]:
    """Người xem các object có P(sai) cao nhất trước. Mỗi điểm: % object xem, % object sai bị LỌT (không ai xem)."""
    order = np.argsort(-p_wrong, kind="stable")
    n, total_wrong = len(y), max(1, int(y.sum()))
    pts = []
    for i in range(steps + 1):
        k = round(n * i / steps)
        missed = int(y[order[k:]].sum())
        pts.append({"review_pct": round(100 * k / max(1, n), 1), "leak_pct": round(100 * missed / max(1, n), 2),
                    "missed_wrong_pct": round(100 * missed / total_wrong, 1)})
    return pts


def feedback_records(ai_items: list[dict], final_coco: dict, match_iou: float = 0.5) -> list[dict]:
    """Kho phản hồi: so object AI với nhãn cuối (cùng ảnh, cùng lớp, IoU mask lớn nhất).

    kept: IoU ≥ 0.95 · edited: match_iou ≤ IoU < 0.95 · deleted: không khớp nhãn cuối nào · added: nhãn cuối không khớp AI.
    """
    from m26pipeline.metrics.miou import _decode

    fin = _index(final_coco)
    names = {c["id"]: c["name"] for c in final_coco.get("categories", [])}
    rows = []
    for item in ai_items:
        im = fin["_by_name"].get(item["image"])
        if im is None:
            continue
        h, w = int(im["height"]), int(im["width"])
        finals = [(names.get(a["category_id"]), _decode(a.get("segmentation"), h, w))
                  for a in fin["_by_img"].get(im["id"], [])]  # nhãn người làm: cờ iscrowd không có nghĩa
        used = set()
        for o in item["objects"]:
            pm = rle_string_to_mask(o["mask"]["size"], o["mask"]["counts"])
            best, bi = 0.0, None
            for j, (lab, fm) in enumerate(finals):
                if j in used or lab != o["label"]:
                    continue
                u = int((pm | fm).sum())
                iou = int((pm & fm).sum()) / u if u else 0.0
                if iou > best:
                    best, bi = iou, j
            if bi is not None and best >= match_iou:
                used.add(bi)
                action = "kept" if best >= 0.95 else "edited"
            else:
                action = "deleted"
            rows.append({"image": item["image"], "label": o["label"], "action": action, "iou_ai_vs_final": round(best, 4),
                         "features": features(MaskResult(**{**o, "mask": RLE(**o["mask"])}))})
        for j, (lab, _) in enumerate(finals):
            if j not in used:
                rows.append({"image": item["image"], "label": lab, "action": "added", "iou_ai_vs_final": 0.0, "features": None})
    return rows


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
