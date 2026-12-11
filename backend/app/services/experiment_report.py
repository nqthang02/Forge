"""Báo cáo thí nghiệm gộp 2 batch A + B (kế hoạch giai đoạn cuối DO-07, SRS 9.2–9.3).

Hai batch thí nghiệm thuộc hai tài khoản → API web không đọc chéo được. Admin chạy
`python -m scripts.report_experiment --batches A B --name exp1` sau khi CẢ HAI đã Đo; kết quả là file tĩnh
`experiments/results/experiment_<tên>.json` (+ `.md`), web đọc qua endpoint #17.

Gộp đúng cách: giây/object gộp = TỔNG giây ÷ TỔNG object (không trung bình các tỉ lệ); mIoU gộp = trung bình mIoU
theo ảnh (đúng định nghĩa SRS 9.1: trung bình các ảnh).
"""
from __future__ import annotations

import json
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path

from app.db import repo_metrics
from app.errors import Invalid
from app.services import cvat_server, measure

NAME_RE = re.compile(r"^[a-z0-9_]{1,40}$")
MIOU_TOLERANCE = 0.02
CAVEATS = [
    "Thời gian Pilot gồm cả thời gian tự duyệt ở Cổng D; Baseline không có bước duyệt",
    "2 người × 50 ảnh: đủ để thấy xu hướng, chưa đủ để kiểm định thống kê",
    "Số 'toàn quy trình' tính cả object ở ảnh Xanh tự nhận (không ai mở); số 'ảnh đã mở' chỉ tính ảnh người đã xem",
]


def _r(x, nd=1):
    return None if x is None else round(x, nd)


def _pct(a, b):
    """% thay đổi từ a (Baseline) sang b (Pilot); âm = giảm."""
    return None if not a or b is None else round((b / a - 1) * 100, 1)


def _branch(rows: list[dict]) -> dict:
    secs = sum(r["seconds"] for r in rows)
    clicks = sum(r["clicks"] for r in rows)
    objs = sum(r["objects"] or 0 for r in rows)
    touched = [r for r in rows if r["touched"]]
    objs_t = sum(r["objects"] or 0 for r in touched)
    mious = [r["miou"] for r in rows if r["miou"] is not None]
    has_log = bool(touched)
    return {
        "images": len(rows), "images_touched": len(touched), "objects": objs, "objects_touched": objs_t,
        "seconds": round(secs, 1), "clicks": clicks,
        "seconds_per_object": _r(secs / objs) if objs and has_log else None,
        "clicks_per_object": _r(clicks / objs) if objs and has_log else None,
        "seconds_per_object_touched": _r(secs / objs_t) if objs_t and has_log else None,
        "clicks_per_object_touched": _r(clicks / objs_t) if objs_t and has_log else None,
        "miou": round(statistics.mean(mious), 3) if mious else None,
        "annotators": sorted({a for r in rows for a in r["annotators"]}),
    }


def _summary(base: dict, pilot: dict) -> dict:
    return {
        "baseline": base, "pilot": pilot,
        "time_saved_pct": None if _pct(base["seconds_per_object"], pilot["seconds_per_object"]) is None
        else -_pct(base["seconds_per_object"], pilot["seconds_per_object"]),
        "time_saved_pct_touched": None if _pct(base["seconds_per_object"], pilot["seconds_per_object_touched"]) is None
        else -_pct(base["seconds_per_object"], pilot["seconds_per_object_touched"]),
        "clicks_change_pct": _pct(base["clicks_per_object"], pilot["clicks_per_object"]),
        "miou_delta": None if base["miou"] is None or pilot["miou"] is None else round(pilot["miou"] - base["miou"], 3),
    }


def _q(values: list[float]) -> dict | None:
    if not values:
        return None
    v = sorted(values)
    if len(v) == 1:
        return {"p25": v[0], "median": v[0], "p75": v[0], "min": v[0], "max": v[0]}
    q = statistics.quantiles(v, n=4, method="inclusive")
    return {"p25": round(q[0], 1), "median": round(q[1], 1), "p75": round(q[2], 1), "min": v[0], "max": v[-1]}


def _verdict(pooled: dict, by_person: dict, quality_issues: list[str]) -> dict:
    """Theo sơ đồ 3.3 của kế hoạch: not_ready → fail_quality → fail_effort → pass_partial → pass_consistent."""
    reasons: list[str] = []
    if quality_issues:
        return {"result": "not_ready", "reasons": quality_issues}
    d = pooled["miou_delta"]
    if d is not None and d < -MIOU_TOLERANCE:
        return {"result": "fail_quality", "reasons": [f"mIoU Pilot thấp hơn Baseline {abs(d):.3f} (> {MIOU_TOLERANCE})"]}
    ts, cc = pooled["time_saved_pct"], pooled["clicks_change_pct"]
    if ts is None or ts <= 0 or (cc is not None and cc >= 0):
        return {"result": "fail_effort", "reasons": ["Pilot không ít thời gian / ít click hơn Baseline"]}
    for who, s in by_person.items():
        ok = (s["time_saved_pct"] or 0) > 0 and (s["miou_delta"] is None or s["miou_delta"] >= -MIOU_TOLERANCE)
        if not ok:
            reasons.append(f"Người {who}: không cải thiện (time saved {s['time_saved_pct']}%, mIoU {s['miou_delta']})")
    return {"result": "pass_partial" if reasons else "pass_consistent", "reasons": reasons}


def build(conn, batch_ids: list[int], name: str, allow_same_user: bool = False,
          allow_mixed_servers: bool = False) -> dict:
    if not NAME_RE.match(name):
        raise Invalid("Tên báo cáo chỉ gồm a–z, 0–9, _ (≤ 40 ký tự)")
    if len(batch_ids) != 2 or batch_ids[0] == batch_ids[1]:
        raise Invalid("Cần đúng 2 batch khác nhau (batch của người A và người B)")
    batches = []
    for bid in batch_ids:
        b = conn.execute("select b.*, u.display_name, u.email from batches b left join users u on u.id = b.user_id "
                         "where b.id = %s", (bid,)).fetchone()
        if b is None:
            raise Invalid(f"Không có batch #{bid}")
        if b["status"] != "measured":
            raise Invalid(f"Batch #{bid} chưa Đo (đang {b['status']})")
        if not b["baseline"] or b["split"] != "experiment":
            raise Invalid(f"Batch #{bid} không phải batch thí nghiệm (split experiment, có Baseline)")
        batches.append(b)
    a, b = batches
    if a["baseline_half"] == b["baseline_half"]:
        raise Invalid("Hai batch phải có nửa Baseline khác nhau (một H1, một H2)")
    if a["user_id"] == b["user_id"] and not allow_same_user:
        raise Invalid("Hai batch phải của hai người khác nhau (thêm --allow-same-user chỉ khi chạy thử)")

    # DO-00 tự động: hai người dùng server CVAT bản nào cũng được, chỉ chặn khi khác công cụ SAM2
    servers = cvat_server.compare(a.get("cvat_server"), b.get("cvat_server"))
    server_caveats = list(servers["notes"])
    for x in batches:
        server_caveats += [f"Batch #{x['id']}: {n}" for n in cvat_server.notes_for(x.get("cvat_server"))]
    server_block: list[str] = []
    if servers["level"] == "mixed":
        if allow_mixed_servers:
            server_caveats.insert(0, "Đã cho phép gộp hai server khác công cụ SAM2 (--allow-mixed-servers): kết quả chỉ để tham khảo")
        else:
            server_block = servers["notes"] + ["Chạy lại trên cùng loại server, hoặc thêm --allow-mixed-servers nếu chỉ cần số tham khảo"]
            server_caveats = []

    rows = {x["id"]: repo_metrics.per_image(conn, x) for x in batches}
    files = [{r["file_name"] for r in rows[x["id"]]} for x in batches]
    if files[0] != files[1]:
        raise Invalid(f"Hai batch không cùng tập ảnh (lệch {len(files[0] ^ files[1])} ảnh)")

    def label(x):
        return (x["display_name"] or x["email"] or f"batch {x['id']}").strip()

    by_person, all_rows, issues = {}, [], []
    for x in batches:
        rs = rows[x["id"]]
        all_rows.extend((x, r) for r in rs)
        s = _summary(_branch([r for r in rs if r["branch"] == "baseline"]), _branch([r for r in rs if r["branch"] == "pilot"]))
        c = measure.compare(conn, x)
        by_person[label(x)] = {"batch_id": x["id"], "baseline_half": x["baseline_half"], **s,
                               "warnings": [w for w in c["warnings"] if not w.startswith("Batch đơn")]}
        issues += [f"{label(x)}: {w}" for w in c["warnings"] if "acceptance" in w or "không nối" in w or "không có thao tác" in w]

    issues = server_block + issues
    base_rows = [r for _, r in all_rows if r["branch"] == "baseline"]
    pilot_rows = [r for _, r in all_rows if r["branch"] == "pilot"]
    pooled = _summary(_branch(base_rows), _branch(pilot_rows))

    pairs = []
    owner = {}
    for x, r in all_rows:
        owner.setdefault(r["file_name"], {})[r["branch"]] = (label(x), r)
    for f in sorted(owner):
        o = owner[f]
        if "baseline" not in o or "pilot" not in o:
            issues.append(f"Ảnh {f} thiếu một nhánh")
            continue
        (wb, rb), (wp, rp) = o["baseline"], o["pilot"]
        pairs.append({
            "file_name": f, "objects": rp["objects"], "risk": rp["risk"],
            "baseline": {"annotator": wb, "seconds_per_object": rb["seconds_per_object"],
                         "clicks_per_object": rb["clicks_per_object"], "miou": rb["miou"]},
            "pilot": {"annotator": wp, "seconds_per_object": rp["seconds_per_object"],
                      "clicks_per_object": rp["clicks_per_object"], "miou": rp["miou"], "touched": rp["touched"],
                      "in_review_sample": rp["in_review_sample"]},
        })
    comparable = [p for p in pairs if p["baseline"]["seconds_per_object"] is not None and p["pilot"]["touched"]
                  and p["pilot"]["seconds_per_object"] is not None]
    faster = sum(1 for p in comparable if p["pilot"]["seconds_per_object"] < p["baseline"]["seconds_per_object"])

    by_risk = {}
    for risk in ("red", "yellow", "green"):
        rr = [r for r in pilot_rows if r["risk"] == risk]
        n = sum(r["objects"] or 0 for r in rr)
        avf = [r["ai_vs_final"] for r in rr if r["ai_vs_final"]]
        tot = {k: sum(v[k] for v in avf) for k in ("kept", "edited", "deleted", "added")}
        ai = tot["kept"] + tot["edited"] + tot["deleted"]
        by_risk[risk] = {"images": len(rr), "objects": n,
                         "seconds_per_object": _r(sum(r["seconds"] for r in rr) / n) if n else None,
                         "miou": round(statistics.mean([r["miou"] for r in rr if r["miou"] is not None]), 3)
                         if any(r["miou"] is not None for r in rr) else None,
                         "ai_vs_final": {**tot, "objects_ai": ai,
                                         "edit_rate": round((tot["edited"] + tot["deleted"]) / ai, 3) if ai else None}}

    report = {
        "name": name, "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "batches": [x["id"] for x in batches], "images": len(files[0]),
        "annotators": [label(x) for x in batches],
        "model_version": a["model_version"], "qc_model": a["qc_model"],
        "pooled": pooled, "by_annotator": by_person,
        "verdict": _verdict(pooled, by_person, issues),
        "paired_images": pairs,
        "share_images_faster": round(faster / len(comparable), 3) if comparable else None,
        "comparable_images": len(comparable),
        "spread": {"baseline_spo": _q([p["baseline"]["seconds_per_object"] for p in comparable]),
                   "pilot_spo": _q([p["pilot"]["seconds_per_object"] for p in comparable])},
        "pilot_by_risk": by_risk,
        "data_quality": {"issues": issues, "pairs": len(pairs), "comparable_pairs": len(comparable)},
        "cvat_servers": {"level": servers["level"], "allowed_mixed": allow_mixed_servers and servers["level"] == "mixed",
                         "batches": {str(x["id"]): x.get("cvat_server") for x in batches}},
        "caveats": server_caveats + CAVEATS,
    }
    return report


def to_markdown(rep: dict) -> str:
    p, b = rep["pooled"]["pilot"], rep["pooled"]["baseline"]
    v = rep["verdict"]
    label = {"not_ready": "CHƯA ĐỦ DỮ LIỆU", "fail_quality": "KHÔNG ĐẠT (chất lượng)", "fail_effort": "KHÔNG ĐẠT (công sức)",
             "pass_partial": "ĐẠT CÓ ĐIỀU KIỆN", "pass_consistent": "ĐẠT · NHẤT QUÁN"}[v["result"]]
    f = lambda x, s="": "–" if x is None else f"{x}{s}"  # noqa: E731
    lines = [
        f"# Báo cáo thí nghiệm `{rep['name']}` – Baseline vs Pilot",
        "",
        f"- Batch: {', '.join('#' + str(x) for x in rep['batches'])} · {rep['images']} ảnh · người làm: "
        f"{', '.join(rep['annotators'])} · model {rep['model_version']} · QC {rep['qc_model'] or 'theo luật'}",
        f"- Tạo lúc {rep['created_at']}",
        "",
        f"**Kết luận: {label}**" + ("" if not v["reasons"] else " – " + "; ".join(v["reasons"])),
        "",
        "## Ba chỉ số (gộp 2 người)",
        "",
        "| Chỉ số | Baseline | Pilot | Thay đổi |",
        "|---|---|---|---|",
        f"| Giây / object (toàn quy trình) | {f(b['seconds_per_object'])} | {f(p['seconds_per_object'])} | time saved {f(rep['pooled']['time_saved_pct'], '%')} |",
        f"| Giây / object (chỉ ảnh đã mở) | {f(b['seconds_per_object'])} | {f(p['seconds_per_object_touched'])} | time saved {f(rep['pooled']['time_saved_pct_touched'], '%')} |",
        f"| Clicks / object | {f(b['clicks_per_object'])} | {f(p['clicks_per_object'])} | {f(rep['pooled']['clicks_change_pct'], '%')} |",
        f"| mIoU so GT | {f(b['miou'])} | {f(p['miou'])} | {f(rep['pooled']['miou_delta'])} |",
        f"| Số object · ảnh đã mở | {b['objects']} · {b['images_touched']}/{b['images']} | {p['objects']} · {p['images_touched']}/{p['images']} | |",
        "",
        "## Theo người",
        "",
        "| Người | Nửa Baseline | Giây/object B → P | Time saved | Clicks/object B → P | mIoU B → P |",
        "|---|---|---|---|---|---|",
    ]
    for who, s in rep["by_annotator"].items():
        lines.append(f"| {who} | {s['baseline_half']} | {f(s['baseline']['seconds_per_object'])} → {f(s['pilot']['seconds_per_object'])} "
                     f"| {f(s['time_saved_pct'], '%')} | {f(s['baseline']['clicks_per_object'])} → {f(s['pilot']['clicks_per_object'])} "
                     f"| {f(s['baseline']['miou'])} → {f(s['pilot']['miou'])} |")
    sh = rep["share_images_faster"]
    lines += ["", f"Ảnh Pilot nhanh hơn Baseline (theo cặp, {rep['comparable_images']} ảnh so được): "
                  f"**{'–' if sh is None else round(sh * 100)}%**", "",
              "## Pilot theo màu Cổng C", "", "| Màu | Ảnh | Object | Giây/object | mIoU | Tỉ lệ AI phải sửa/xoá |",
              "|---|---|---|---|---|---|"]
    for risk, lab in (("red", "Đỏ"), ("yellow", "Vàng"), ("green", "Xanh")):
        r = rep["pilot_by_risk"][risk]
        lines.append(f"| {lab} | {r['images']} | {r['objects']} | {f(r['seconds_per_object'])} | {f(r['miou'])} | "
                     f"{f(r['ai_vs_final']['edit_rate'])} |")
    lines += ["", "## Chất lượng dữ liệu", ""]
    lines += [f"- {i}" for i in rep["data_quality"]["issues"]] or ["- Không có cảnh báo"]
    sv = rep.get("cvat_servers") or {}
    lv = {"same": "cùng server, cùng bản", "compatible": "khác server/bản, cùng công cụ", "mixed": "khác công cụ SAM2",
          "unknown": "chưa đủ thông tin"}.get(sv.get("level"), "–")
    lines += ["", f"## Server CVAT ({lv})", ""] + [f"- Batch #{k}: {cvat_server.label(v)}" for k, v in (sv.get("batches") or {}).items()]
    lines += ["", "## Lưu ý khi đọc", ""] + [f"- {c}" for c in rep["caveats"]]
    return "\n".join(lines) + "\n"


def write(rep: dict, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    j = out_dir / f"experiment_{rep['name']}.json"
    m = out_dir / f"experiment_{rep['name']}.md"
    j.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    m.write_text(to_markdown(rep), encoding="utf-8")
    idx_p = out_dir / "experiment_index.json"
    try:
        idx = json.loads(idx_p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        idx = {}
    for bid in rep["batches"]:
        idx[str(bid)] = f"experiment_{rep['name']}"
    idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=2), encoding="utf-8")
    return [j, m, idx_p]
