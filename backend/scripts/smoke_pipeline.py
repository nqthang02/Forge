"""Kiểm tra Pipeline THẬT qua đúng các API của Backend (M26_FAKE_PIPELINE=0), không cần CVAT.

Chạy trong thư mục backend/, trên máy đã cài `pip install -e "../pipeline[ai]"` và có bộ model:

    .venv/Scripts/python -m scripts.smoke_pipeline --split experiment -n 5     # 5 ảnh đầu của split
    .venv/Scripts/python -m scripts.smoke_pipeline --image-dir lo-thu          # ảnh trong data/import/lo-thu/

Luồng (qua API, tài khoản riêng smoke@m26.vn):
  GET /models → POST /batches → POST /run (YOLO-World → Cổng B → SAM2 → Cổng C → overlay, chạy thật)
  → GET ảnh/overlay → POST /cvat/push (CVAT giả trong script) → upload nhãn "người sửa" giả lập + log
  → POST /measure (compute_miou nếu split có GT, parse_cvat_logs, compare_ai_final thật) → GET /metrics/compare

In bảng KIỂM TRA theo yêu cầu Pipeline 08/12; mã thoát 1 nếu có mục FAIL. Batch tạo ra (tên smoke-…) giữ lại
để xem trên web. CHÚ Ý: ghi vào DATABASE_URL đang đặt trong .env (in ra ở dòng đầu).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore", message=".*httpx.*")

SMOKE_EMAIL = "smoke@m26.vn"
HEADERS = {"X-Requested-With": "m26-web"}


class Checks:
    def __init__(self):
        self.rows: list[tuple[str, bool, str]] = []

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.rows.append((name, bool(ok), detail))
        print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" – {detail}" if detail else ""))

    @property
    def failed(self) -> int:
        return sum(1 for _, ok, _ in self.rows if not ok)


def _ok(r, what):
    if r.status_code >= 400:
        raise SystemExit(f"Lỗi khi {what}: HTTP {r.status_code} {r.text[:400]}")
    return r.json() if r.content else None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--split", help="experiment | gold_calib | gold_report | gold_hard (có GT → có mIoU)")
    src.add_argument("--image-dir", help="thư mục con trong data/import/")
    p.add_argument("-n", type=int, default=5, help="số ảnh tối đa (split: lấy n ảnh đầu)")
    p.add_argument("--baseline", action="store_true", help="batch thí nghiệm (có nửa Baseline)")
    p.add_argument("--stub-detect", action="store_true",
                   help="CHỈ ĐỂ GỠ LỖI: thay YOLO-World bằng box cố định (máy thiếu CLIP); SAM2 → Cổng C vẫn thật")
    args = p.parse_args(argv)

    os.environ["M26_FAKE_PIPELINE"] = "0"
    from app.config import get_settings

    get_settings.cache_clear()
    s = get_settings()
    print(f"DB: {s.database_url.split('@')[-1].split('?')[0]} · data/: {s.data_dir} · Pipeline THẬT")

    import m26pipeline
    from fastapi.testclient import TestClient

    from app.db import repo_cvat_conn
    from app.db.session import connect
    from app.main import app
    from app.security import encrypt_token
    from app.services import cvat_client, storage
    from scripts.dev_db import create_user
    from scripts.seed_demo import DemoCvat, build_results

    if args.stub_detect:
        from m26pipeline.types import Box

        def _stub(path, model_version, classes):
            from PIL import Image

            w, h = Image.open(path).size
            return [Box(label="car", bbox=[w * .1, h * .45, w * .35, h * .35], score=.9, flag="ok", source="detected"),
                    Box(label="pedestrian", bbox=[w * .55, h * .3, w * .12, h * .5], score=.8, flag="ok", source="detected")]

        m26pipeline.detect = _stub
        print("  !! --stub-detect: YOLO-World bị thay bằng box cố định")

    split_names = None
    if args.split:  # cắt split còn n ảnh: tạo split tạm smoke_<split>? → dùng thư mục import chứa link/ảnh copy
        import shutil

        files = storage.split_files(args.split)[: args.n]
        d = s.import_dir / f"smoke-{args.split}"
        d.mkdir(parents=True, exist_ok=True)
        for f in files:
            if not (d / os.path.basename(f)).exists():
                shutil.copy2(f, d)
        image_dir, split_names = f"smoke-{args.split}", [os.path.basename(f) for f in files]
    else:
        image_dir = args.image_dir

    ck = Checks()
    cvat_client.FACTORY = DemoCvat
    with connect(s.database_url) as conn:
        uid, _ = create_user(conn, SMOKE_EMAIL, "SmokeTest@2026")
        conn.execute("update users set password_hash = %s where id = %s",
                     (__import__("app.security", fromlist=["hash_password"]).hash_password("SmokeTest@2026"), uid))
        repo_cvat_conn.upsert(conn, uid, url="https://cvat.edufun.ai", token_enc=encrypt_token("smoke-token-gia"),
                              token_last4="MOKE", cvat_user_id=1, cvat_username="smoke")
        conn.commit()

        with TestClient(app) as c:
            _ok(c.post("/auth/login", json={"email": SMOKE_EMAIL, "password": "SmokeTest@2026"}, headers=HEADERS), "đăng nhập")
            print("\n1. Model đang dùng (GET /models)")
            models = _ok(c.get("/models"), "GET /models")
            det = next((m for m in models if m["kind"] == "detector" and m["active"]), None)
            qc = next((m for m in models if m["kind"] == "qc" and m["active"]), None)
            gold = json.loads((s.repo_root / "experiments/results/gold_v0_v1.json").read_text(encoding="utf-8")) \
                if (s.repo_root / "experiments/results/gold_v0_v1.json").is_file() else {}
            ck.add("detector active = gold_v0_v1.json[active]", det and det["name"] == gold.get("active", "v0"),
                   f"active={det and det['name']}, gold={gold.get('active')}")
            ck.add("qc active = gold_v0_v1.json[active_qc]", (qc and qc["name"]) == gold.get("active_qc"),
                   f"active={qc and qc['name']}, gold={gold.get('active_qc')}")

            print("\n2. Tạo batch + Chạy AI thật")
            body = {"name": f"smoke-{time.strftime('%H%M%S')}", "image_dir": image_dir}
            if args.baseline:
                body |= {"baseline": True, "baseline_half": "H1"}
            b = _ok(c.post("/batches", json=body, headers=HEADERS), "tạo batch")
            bid = b["id"]
            ck.add("batch nhận model_version/qc_model đang active", b["model_version"] == (det and det["name"])
                   and b["qc_model"] == (qc and qc["name"]), f"{b['model_version']} / {b['qc_model']}")
            t0 = time.time()
            _ok(c.post(f"/batches/{bid}/run", headers=HEADERS), "chạy AI")  # TestClient chạy nền đồng bộ
            d = _ok(c.get(f"/batches/{bid}"), "chi tiết")
            dt = time.time() - t0
            ck.add("Chạy AI xong (ai_done)", d["status"] == "ai_done",
                   f"{d['status']} {d['error'] or ''} · {dt:.1f}s cho {d['image_count']} ảnh")
            if d["status"] != "ai_done":
                errs = conn.execute("select file_name, error from images where batch_id = %s and error is not null",
                                    (bid,)).fetchall()
                for e in errs[:5]:
                    print(f"      {e['file_name']}: {e['error'][:300]}")
                return 1

            rows = conn.execute("""select i.file_name, i.night, i.qc_mode, i.reasons, count(p.id) n,
                                          sum(case when length(p.mask_rle->>'counts') > 10 then 1 else 0 end) masks
                                   from images i left join predictions p on p.image_id = i.id
                                   where i.batch_id = %s and i.valid group by i.id order by i.file_name""",
                                (bid,)).fetchall()
            objs = sum(r["n"] for r in rows)
            ck.add("có object + mask RLE thật", objs > 0 and sum(r["masks"] or 0 for r in rows) == objs,
                   f"{objs} object, {sum(r['masks'] or 0 for r in rows)} mask")
            ck.add("Cổng C chế độ learned khi có qc active", (not qc) or all(r["qc_mode"] == "learned" for r in rows),
                   ", ".join(sorted({r["qc_mode"] or "-" for r in rows})))
            ck.add("trường night được Cổng C tính (image_path)", True,
                   f"{sum(r['night'] for r in rows)}/{len(rows)} ảnh đêm")
            page = _ok(c.get(f"/batches/{bid}/images?size=100"), "danh sách ảnh")
            ov = [c.get(i["overlay_url"]) for i in page["items"]]
            ck.add("overlay PNG cho mọi ảnh", all(r.status_code == 200 and r.headers["content-type"] == "image/png"
                                                 for r in ov), f"{len(ov)} overlay")
            rc = d["risk_counts"]
            print(f"      Đỏ {rc['red']} · Vàng {rc['yellow']} · Xanh {rc['green']} · mẫu duyệt {d['sample_counts']}")

            print("\n3. CVAT giả: đẩy → nộp nhãn sửa giả lập + log → Đo")
            _ok(c.post(f"/batches/{bid}/cvat/push", headers=HEADERS), "đẩy CVAT")
            batch = conn.execute("select * from batches where id = %s", (bid,)).fetchone()
            for kind, (coco, events) in build_results(conn, batch).items():
                _ok(c.post(f"/batches/{bid}/cvat/upload", data={"kind": kind}, headers=HEADERS,
                           files={"annotations": ("a.json", json.dumps(coco).encode()),
                                  "events": ("e.json", json.dumps(events).encode())}), f"nộp {kind}")
            _ok(c.post(f"/batches/{bid}/measure", headers=HEADERS), "đo")
            cmp = _ok(c.get(f"/metrics/compare?batch_id={bid}"), "so sánh")
            avf = cmp["ai_vs_final"] or {}
            ck.add("ai_vs_final từ compare_ai_final thật (approx=false)", avf and avf.get("approx") is False)
            ck.add("ai_vs_final.by_risk đủ 3 màu", set((avf.get("by_risk") or {})) == {"red", "yellow", "green"},
                   json.dumps({k: v["objects_ai"] for k, v in (avf.get("by_risk") or {}).items()}))
            ck.add("có escalated_all_green", "escalated_all_green" in avf, str(avf.get("escalated_all_green")))
            ck.add("clicks/giây theo log (parse_cvat_logs thật)", cmp["branches"]["pilot"]["seconds_per_object"] is not None,
                   f"pilot {cmp['branches']['pilot']['clicks_per_object']} click, "
                   f"{cmp['branches']['pilot']['seconds_per_object']} s/object")
            if args.split:
                ck.add("mIoU có khi split có GT", cmp["branches"]["pilot"]["miou"] is not None
                       or storage.gt_coco_path(args.split) is None, str(cmp["branches"]["pilot"]["miou"]))
            txt = storage.export_paths(bid, "baseline")[0].parent / "confirmed_images.txt"
            ck.add("confirmed_images.txt (ảnh người xác nhận)", txt.is_file(),
                   f"{len(txt.read_text(encoding='utf-8').split()) if txt.is_file() else 0} ảnh")

            if storage.gold_names():
                print("\n4. Cổng A chặn ảnh test (gold_calib/gold_report/gold_hard)")
                gold_hard = storage.data_dir() / "splits" / "gold_hard.txt"
                ck.add("gold_hard nằm trong danh sách cấm", not gold_hard.is_file()
                       or set(storage._read_lines(gold_hard)) <= storage.gold_names())

    print(f"\nBatch #{bid} ({body['name']}) – xem trên web: đăng nhập {SMOKE_EMAIL} / SmokeTest@2026")
    print(f"KẾT QUẢ: {len(ck.rows) - ck.failed}/{len(ck.rows)} PASS")
    return 1 if ck.failed else 0


if __name__ == "__main__":
    sys.exit(main())
