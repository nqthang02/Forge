"""Tổng hợp kết quả 4 cổng (A, B, C, D) cho một batch (UX-03)."""
from __future__ import annotations

from app.db import repo_batches, repo_cvat, repo_metrics
from app.services import pipeline

GateStatus = str  # pending | running | done | failed


def _gate_statuses(batch_status: str) -> dict[str, GateStatus]:
    a = "pending" if batch_status == "created" else "done"
    if batch_status == "ai_running":
        b = c = "running"
    elif batch_status in ("ai_done", "in_cvat", "results_pulled", "measured"):
        b = c = "done"
    elif batch_status == "failed":
        b = c = "failed"
    else:
        b = c = "pending"

    if batch_status == "measured":
        d = "done"
    elif batch_status in ("in_cvat", "results_pulled"):
        d = "running"
    else:
        d = "pending"
    return {"A": a, "B": b, "C": c, "D": d}


def _qc_thresholds(raw: dict, qc_mode: str | None) -> dict[str, float]:
    if qc_mode == "learned" and "learned_red_below" in raw and "learned_green_from" in raw:
        red_below = float(raw["learned_red_below"])
        green_from = float(raw["learned_green_from"])
    else:
        red_below = float(raw.get("red_below", 0.5))
        green_from = float(raw.get("green_from", 0.85))
    return {
        "red_below": round(red_below, 4),
        "green_from": round(green_from, 4),
        "sample_yellow": float(raw.get("sample_yellow", 0.2)),
        "sample_green": float(raw.get("sample_green", 0.05)),
    }


def _job_counts(tasks: list[dict]) -> dict[str, int]:
    total = in_val = accepted = 0
    for t in tasks:
        for j in t.get("jobs") or []:
            total += 1
            stage = (j.get("stage") or "").lower()
            state = (j.get("state") or "").lower()
            if stage == "acceptance" or state == "completed":
                accepted += 1
            elif stage == "validation":
                in_val += 1
    return {"total": total, "in_validation": in_val, "accepted": accepted}


def build(conn, batch: dict) -> dict:
    bid = batch["id"]
    st = _gate_statuses(batch["status"])
    data = repo_batches.gate_counts(conn, bid)
    cfg = pipeline.config()
    rules = {k: float(v) for k, v in (cfg.get("qc_boxes") or {}).items() if isinstance(v, (int, float))}

    ev_pilot = repo_metrics.evals(conn, bid).get("pilot")
    avf = (ev_pilot or {}).get("ai_vs_final") or {}
    esc = bool(avf.get("escalated_all_green"))

    # Cổng D chỉ duyệt nhánh Pilot (batch thí nghiệm: nửa Baseline vẽ tay, không có mask AI để duyệt)
    sample_green = data["p_green"] if esc else data["s_green"]
    req_images = data["p_red"] + data["s_yellow"] + sample_green

    boxes_det = data["boxes_detected"]
    boxes_kept = data["boxes_kept"]
    dropped = (boxes_det - boxes_kept) if (boxes_det is not None and boxes_kept is not None) else None

    tasks = repo_cvat.list_for_batch(conn, bid)
    by_risk_raw = avf.get("by_risk") or {}
    edit_rate_by_risk = (
        {r: (by_risk_raw.get(r) or {}).get("edit_rate") for r in ("red", "yellow", "green")}
        if by_risk_raw
        else None
    )

    return {
        "batch_id": bid,
        "batch_status": batch["status"],
        "gates": {
            "A": {
                "status": st["A"],
                "valid": data["valid"],
                "invalid": data["invalid"],
                "by_reason": data["by_reason"],
            },
            "B": {
                "status": st["B"],
                "boxes_detected": boxes_det,
                "boxes_kept": boxes_kept,
                "boxes_suspect": data["boxes_suspect"],
                "dropped": dropped,
                "dropped_by_reason": None,
                "rules": rules,
            },
            "C": {
                "status": st["C"],
                "qc_mode": data["qc_mode"],
                "qc_model": batch["qc_model"],
                "thresholds": _qc_thresholds(batch["thresholds"] or {}, data["qc_mode"]),
                "counts": {"red": data["red"], "yellow": data["yellow"], "green": data["green"]},
                "counts_pilot": {"red": data["p_red"], "yellow": data["p_yellow"], "green": data["p_green"]},
                "sample": {"red": data["p_red"], "yellow": data["s_yellow"], "green": sample_green},
                "errors": data["errors"],
            },
            "D": {
                "status": st["D"],
                "required_images": req_images,
                "jobs": _job_counts(tasks),
                "measured": batch["status"] == "measured",
                "green_sample_images": avf.get("green_sample_images") if avf else None,
                "green_sample_error_rate": avf.get("green_sample_error_rate") if avf else None,
                "green_alert": bool(avf.get("green_alert", False)),
                "escalated_all_green": esc,
                "edit_rate_by_risk": edit_rate_by_risk,
            },
        },
    }
