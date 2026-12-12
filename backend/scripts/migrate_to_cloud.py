"""Đưa file của các batch CŨ (đang nằm trong data/ của máy này) lên cloud – kế hoạch lưu ảnh cloud 12/12.

Chạy trong thư mục backend/, .env đã có M26_STORAGE=s3 + S3_* (xem backend/README.md mục "Lưu ảnh lên cloud"):

    .venv/Scripts/python -m scripts.migrate_to_cloud                 # CHẠY THỬ: chỉ liệt kê, không đẩy gì
    .venv/Scripts/python -m scripts.migrate_to_cloud --apply         # đẩy thật
    .venv/Scripts/python -m scripts.migrate_to_cloud --apply --email ban@m26.vn   # chỉ batch của 1 tài khoản
    .venv/Scripts/python -m scripts.migrate_to_cloud --apply --all-images         # cả ảnh batch tạo từ split/thư mục chung

- Mỗi máy chỉ có file của batch tạo trên máy đó → chạy script trên TỪNG máy đã tạo batch.
- Đẩy: ảnh gốc của batch tải lên (data/import/uploads/...), overlay, COCO của AI, export + log CVAT,
  confirmed_images.txt. Ảnh batch tạo từ split BDD100K / thư mục chung chỉ đẩy khi có --all-images (có thể rất nhiều).
- Chạy lại an toàn: file đã có trên cloud cùng dung lượng thì bỏ qua. Không xóa file local nào.
- Điền images.bytes còn trống (để tính hạn mức) khi --apply.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.config import get_settings
from app.db.session import connect, init_schema
from app.services import blob, storage


def _remote_size(key: str) -> int | None:
    from botocore.exceptions import ClientError

    s = get_settings()
    try:
        return blob._s3().head_object(Bucket=s.s3_bucket, Key=blob.full_key(key))["ContentLength"]
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return None
        raise


def collect(conn, email: str | None, all_images: bool) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """→ (file cần đưa lên [(batch_id, giá trị đường dẫn trong DB)], ảnh cần điền bytes [(image_id, path)])."""
    where, params = "", []
    if email:
        where, params = "where u.email = %s", [email.lower()]
    batches = conn.execute(
        f"select b.* from batches b left join users u on u.id = b.user_id {where} order by b.id", params
    ).fetchall()
    uploads_root = storage.to_db(get_settings().import_dir) + "/uploads/"
    files: list[tuple[int, str]] = []
    sizes: list[tuple[int, str]] = []
    for b in batches:
        bid = b["id"]
        own = (b["image_dir"] or "").replace("\\", "/").startswith(uploads_root)
        for img in conn.execute("select id, path, overlay_path, bytes from images where batch_id = %s", (bid,)):
            if own or all_images:
                files.append((bid, img["path"]))
            if img["overlay_path"]:
                files.append((bid, img["overlay_path"]))
            if img["bytes"] is None:
                sizes.append((img["id"], img["path"]))
        for t in conn.execute("select kind, export_path, events_path from cvat_tasks where batch_id = %s", (bid,)):
            files += [(bid, v) for v in (t["export_path"], t["events_path"]) if v]
        out = storage.data_dir() / "outputs" / str(bid)
        files += [(bid, storage.to_db(p)) for p in sorted(out.glob("coco_*.json"))]
        txt = storage.data_dir() / "cvat_exports" / str(bid) / "confirmed_images.txt"
        if txt.is_file():
            files.append((bid, storage.to_db(txt)))
    return files, sizes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="đẩy thật (mặc định chỉ chạy thử)")
    ap.add_argument("--email", help="chỉ batch của tài khoản này")
    ap.add_argument("--all-images", action="store_true", help="đẩy cả ảnh batch tạo từ split/thư mục dùng chung")
    args = ap.parse_args(argv)

    s = get_settings()
    if not blob.enabled() or not s.s3_bucket:
        print("Chưa bật lưu cloud: đặt M26_STORAGE=s3 và S3_* trong .env (backend/README.md).", file=sys.stderr)
        return 2

    with connect(s.database_url) as conn:
        init_schema(conn)
        files, sizes = collect(conn, args.email, args.all_images)
        todo, done, missing, outside, total = [], 0, [], 0, 0
        seen: set[str] = set()
        for bid, value in files:
            p = storage.from_db(value)
            key = blob.key_of(p) if p else None
            if key is None:
                outside += 1
                continue
            if key in seen:
                continue
            seen.add(key)
            if not p.is_file():
                missing.append((bid, key))
                continue
            size = p.stat().st_size
            if _remote_size(key) == size:
                done += 1
                continue
            todo.append((p, key))
            total += size

        print(f"Bucket {s.s3_bucket} (tiền tố '{s.s3_prefix}'):")
        print(f"  cần đẩy       : {len(todo)} file, {total / 1024 / 1024:.1f} MB")
        print(f"  đã có trên cloud: {done}")
        print(f"  thiếu trên máy này: {len(missing)} (batch tạo ở máy khác → chạy script trên máy đó)")
        if outside:
            print(f"  bỏ qua {outside} file nằm ngoài data/ (đặt M26_IMPORT_ROOT bên trong data/ để đưa lên cloud)")
        for bid, key in missing[:10]:
            print(f"    - batch {bid}: {key}")

        if not args.apply:
            print("\nCHẠY THỬ – chưa đẩy gì. Thêm --apply để đẩy thật.")
            return 0

        for i, (p, key) in enumerate(todo, 1):
            blob.push(p)
            if i % 50 == 0 or i == len(todo):
                print(f"  đã đẩy {i}/{len(todo)}")
        n = 0
        for image_id, value in sizes:
            p = storage.from_db(value)
            if p and p.is_file():
                conn.execute("update images set bytes = %s where id = %s", (p.stat().st_size, image_id))
                n += 1
        conn.commit()
        print(f"Xong. Điền dung lượng cho {n} ảnh.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
