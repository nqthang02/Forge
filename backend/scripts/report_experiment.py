"""Gộp 2 batch thí nghiệm (người A + người B) thành báo cáo Baseline vs Pilot công bằng (kế hoạch giai đoạn cuối DO-07).

Chạy trong backend/ (DATABASE_URL trong .env trỏ tới DB chứa cả 2 batch), sau khi CẢ HAI batch đã Đo:

    .venv/Scripts/python -m scripts.report_experiment --batches 21 22 --name exp1
    .venv/Scripts/python -m scripts.report_experiment --batches 5 6 --name thu --allow-same-user   # chạy thử 1 người

Hai người dùng server CVAT khác nhau vẫn gộp được (báo cáo ghi lưu ý); chỉ khi một bên có SAM2, bên kia không
thì kết luận là "chưa đủ dữ liệu" – thêm --allow-mixed-servers nếu chỉ cần số tham khảo.

Ghi experiments/results/experiment_<tên>.json + .md + experiment_index.json (batch → báo cáo).
Web đọc qua GET /experiments/experiment_<tên> (tab "Thí nghiệm gộp" ở trang So sánh). Chỉ ĐỌC DB.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.config import get_settings
from app.db.session import connect
from app.errors import Invalid
from app.services import experiment_report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--batches", nargs=2, type=int, required=True, metavar=("A", "B"))
    ap.add_argument("--name", required=True, help="a-z, 0-9, _ (vd exp1)")
    ap.add_argument("--allow-same-user", action="store_true", help="chỉ khi chạy thử: cho 2 batch cùng một người")
    ap.add_argument("--allow-mixed-servers", action="store_true",
                    help="cho gộp hai batch làm trên server CVAT khác công cụ SAM2 (kết quả chỉ để tham khảo)")
    ap.add_argument("--out", type=Path, default=None, help="thư mục ghi (mặc định experiments/results/)")
    args = ap.parse_args()
    s = get_settings()
    out = args.out or Path(s.repo_root) / "experiments" / "results"
    with connect(s.database_url) as conn:
        try:
            rep = experiment_report.build(conn, args.batches, args.name, allow_same_user=args.allow_same_user,
                                           allow_mixed_servers=args.allow_mixed_servers)
        except Invalid as e:
            print(f"Không tạo được báo cáo: {e}", file=sys.stderr)
            return 1
    for p in experiment_report.write(rep, out):
        print(f"Đã ghi {p}")
    v = rep["verdict"]
    print(f"Kết luận: {v['result']}" + (f" – {'; '.join(v['reasons'])}" if v["reasons"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
