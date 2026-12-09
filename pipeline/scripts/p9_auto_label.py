"""Gán nhãn tự động 1 lệnh (chạy thử luồng "tải ảnh lên → bấm bắt đầu → nhận ảnh đã gán nhãn"), không cần web/CVAT.

Theo đúng quy trình chốt (SRS 4.1), dùng bộ model ĐANG DÙNG trong experiments/results/gold_v0_v1.json (v8):
  GĐ1 kiểm tra ảnh (validate_images) → GĐ2 YOLO-World → Cổng B → SAM2 (decoder fine-tune) → Cổng C learned QC
  → Đỏ / Vàng / Xanh + mẫu duyệt Cổng D → xuất COCO (import CVAT được) + ảnh overlay + trang index.html để người kiểm tra.
Bước người (GĐ3: sửa trên CVAT) vẫn là người làm – script chỉ chuẩn bị nhãn AI và chỉ chỗ cần xem.
Chỉ suy luận trên CPU, không train.

    .venv/Scripts/python scripts/p9_auto_label.py --dir D:/anh_cua_toi            # mọi ảnh jpg/png trong thư mục
    .venv/Scripts/python scripts/p9_auto_label.py --dir D:/anh --n 10 --model v0  # thử model khác

Kết quả: data/outputs/auto/<tên thư mục>/
    index.html      mở bằng trình duyệt: ảnh xếp Đỏ → Vàng → Xanh, đánh dấu ảnh phải duyệt
    overlay/*.jpg   ảnh đã tô mask, nhãn lớp, huy hiệu rủi ro
    coco_ai.json    nhãn AI dạng COCO 1.0 (mask RLE) – import vào CVAT để sửa
    results.json    chi tiết mỗi ảnh (rủi ro, điểm, lý do, object) · invalid.json ảnh bị loại + lý do
"""
from __future__ import annotations

import argparse
import html
import json
import sys
import time
import warnings
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# qc-8.joblib lưu bằng sklearn 1.6.1 (Colab), máy local 1.9.1: đã kiểm tra p_wrong khớp (lệch 0.0) → tắt cảnh báo
warnings.filterwarnings("ignore", message="Trying to unpickle estimator")

from m26pipeline import CLASSES, load_config, to_coco, validate_images  # noqa: E402
from m26pipeline.config import OUTPUTS_DIR, REPO_ROOT  # noqa: E402
from m26pipeline.types import to_dict  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from p8_demo_compare import PANEL_W, RISK_VN, masks_of, panel, run_bundle  # noqa: E402

ORDER = ("red", "yellow", "green")
RISK_HEX = {"red": "#dc2626", "yellow": "#d97706", "green": "#16a34a"}
REASON_VN = {"not_found": "không tìm thấy", "corrupt": "file hỏng", "wrong_format": "sai định dạng",
             "wrong_size": "ảnh quá nhỏ", "blurry": "ảnh mờ"}


def pick_bundle(model: str) -> tuple[str, str, str | None]:
    gold = json.loads((REPO_ROOT / "experiments" / "results" / "gold_v0_v1.json").read_text(encoding="utf-8"))
    act = model or gold["active"]
    if act == "v0":
        return "v0", "v0", None
    if act == gold["active"]:
        return act, gold.get("active_sam", f"sam_{act}").removeprefix("sam_"), gold.get("active_qc")
    return act, act, None


def write_html(out: Path, rows: list[dict], invalid: list[dict], info: dict) -> None:
    e = html.escape
    cnt = Counter(r["risk"] for r in rows)
    must = sum(r["review"] for r in rows)
    parts = [f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Nhãn AI – {e(info['source'])}</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#111827;background:#f9fafb}}
h1{{font-size:22px;margin:0 0 4px}} .sub{{color:#4b5563;margin-bottom:16px}}
.stat{{display:inline-block;padding:8px 14px;border-radius:8px;color:#fff;margin-right:8px;font-weight:600}}
h2{{margin-top:28px;font-size:18px}} .grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax({PANEL_W // 2 + 40}px,1fr));gap:14px}}
.card{{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:8px}} .card img{{width:100%;border-radius:4px}}
.card.review{{border:3px solid #111827}} .tag{{font-size:12px;background:#111827;color:#fff;padding:2px 6px;border-radius:4px}}
.meta{{font-size:13px;color:#374151;margin-top:4px}} table{{border-collapse:collapse}} td,th{{border:1px solid #e5e7eb;padding:4px 8px}}</style>
</head><body><h1>Nhãn AI tự động – {e(info['source'])}</h1>
<div class="sub">Model {e(info['detector'])} + SAM {e(info['sam'])} + QC {e(info['qc'])} · {info['images']} ảnh hợp lệ,
{len(invalid)} ảnh bị loại · {info['seconds_per_image']} giây/ảnh (CPU) · {e(info['generated_at'])}</div>
<div>""" + "".join(f'<span class="stat" style="background:{RISK_HEX[k]}">{RISK_VN[k]}: {cnt.get(k, 0)}</span>' for k in ORDER)
             + f"""</div><p><b>Cần người xem: {must} ảnh</b> (viền đen, nhãn "DUYỆT") = mọi ảnh Đỏ + mẫu Vàng/Xanh.
Ảnh Xanh không có nhãn DUYỆT được nhận luôn. Sửa nhãn: import <code>coco_ai.json</code> vào CVAT (COCO 1.0).</p>"""]
    for k in ORDER:
        rs = [r for r in rows if r["risk"] == k]
        if not rs:
            continue
        parts.append(f'<h2 style="color:{RISK_HEX[k]}">{RISK_VN[k]} – {len(rs)} ảnh</h2><div class="grid">')
        for r in rs:
            cls = ", ".join(f"{c} {n}" for c, n in r["classes"].items()) or "không có vật thể"
            why = ", ".join(r["reasons"])
            parts.append(f'<div class="card{" review" if r["review"] else ""}"><a href="overlay/{e(r["overlay"])}" target="_blank">'
                         f'<img loading="lazy" src="overlay/{e(r["overlay"])}"></a><div class="meta">'
                         f'{"<span class=tag>DUYỆT</span> " if r["review"] else ""}<b>{e(r["image"])}</b> · điểm {r["score"]:.2f}'
                         f'<br>{e(cls)}{"<br>Lý do: " + e(why) if why else ""}</div></div>')
        parts.append("</div>")
    if invalid:
        parts.append("<h2>Ảnh bị loại (GĐ1)</h2><table><tr><th>Ảnh</th><th>Lý do</th></tr>" + "".join(
            f"<tr><td>{e(Path(i['path']).name)}</td><td>{e(REASON_VN.get(i['reason'], i['reason']))}</td></tr>" for i in invalid)
                     + "</table>")
    parts.append("</body></html>")
    (out / "index.html").write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True, help="thư mục ảnh (jpg/png)")
    ap.add_argument("--n", type=int, default=0, help="chỉ lấy N ảnh đầu (0 = tất cả)")
    ap.add_argument("--model", default="", help="mặc định: active trong gold_v0_v1.json (v8); 'v0' để so")
    ap.add_argument("--out", default="", help="thư mục kết quả (mặc định data/outputs/auto/<tên thư mục>)")
    a = ap.parse_args()

    src = Path(a.dir)
    files = sorted(str(p) for p in src.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    files = files[: a.n] if a.n else files
    if not files:
        sys.exit(f"[LỖI] Không có ảnh jpg/png trong {src}")
    det, sam, qc = pick_bundle(a.model)
    out = Path(a.out) if a.out else OUTPUTS_DIR / "auto" / src.name
    (out / "overlay").mkdir(parents=True, exist_ok=True)

    v = validate_images(files)
    print(f"GĐ1: {len(v.valid)}/{len(files)} ảnh hợp lệ · bộ model {det} + sam_{sam} + {qc or 'rule'} → {out}", flush=True)
    thr = load_config()["qc_masks"]
    results, rows, sizes, t0 = [], [], {}, time.time()
    for i, p in enumerate(v.valid, 1):
        path = Path(p)
        res, hw, sec = run_bundle(path, det, sam, qc, thr)
        results.append(res)
        sizes[path.name] = hw
        ov = f"{path.stem}.jpg"
        sub = f"{len(res.objects)} vật thể · điểm {res.score:.2f}" + (" · DUYỆT" if res.in_review_sample else "")
        panel(path, masks_of(res), path.name, sub, res.risk).save(out / "overlay" / ov, quality=88)
        rows.append({"image": path.name, "risk": res.risk, "score": round(res.score, 3), "review": bool(res.in_review_sample),
                     "reasons": res.reasons, "night": res.night, "overlay": ov,
                     "classes": dict(Counter(o.label for o in res.objects).most_common())})
        print(f"  [{i}/{len(v.valid)}] {path.name}: {RISK_VN[res.risk]} · {len(res.objects)} vật · {sec:.1f}s", flush=True)
    rows.sort(key=lambda r: (ORDER.index(r["risk"]), r["score"]))

    coco = to_coco(results, {Path(p).name: Path(p).name for p in v.valid}, CLASSES, sizes)
    (out / "coco_ai.json").write_text(json.dumps(coco), encoding="utf-8")
    (out / "results.json").write_text(json.dumps({"rows": rows, "objects": to_dict(results)}, ensure_ascii=False), encoding="utf-8")
    (out / "invalid.json").write_text(json.dumps(v.invalid, ensure_ascii=False, indent=2), encoding="utf-8")
    n = max(1, len(v.valid))
    info = {"source": src.name, "detector": det, "sam": f"sam_{sam}" if sam != "v0" else "gốc", "qc": qc or "rule",
            "images": len(v.valid), "seconds_per_image": round((time.time() - t0) / n, 1),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    write_html(out, rows, v.invalid, info)
    cnt = Counter(r["risk"] for r in rows)
    summary = {**info, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "invalid": len(v.invalid),
               "risk": {k: cnt.get(k, 0) for k in ORDER}, "must_review": sum(r["review"] for r in rows),
               "objects": sum(len(r.objects) for r in results)}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nXong: Đỏ {cnt.get('red', 0)} · Vàng {cnt.get('yellow', 0)} · Xanh {cnt.get('green', 0)} · "
          f"cần duyệt {summary['must_review']} ảnh\nMở: {out / 'index.html'}")


if __name__ == "__main__":
    main()
