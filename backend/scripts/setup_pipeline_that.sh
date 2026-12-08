#!/usr/bin/env bash
# Chuẩn bị máy chạy Pipeline THẬT cho Backend (Windows Git Bash, chạy trong thư mục backend/):
#   bash scripts/setup_pipeline_that.sh            # cài thư viện AI + tải model v0 + kiểm tra bộ v8, ảnh, .env
#   bash scripts/setup_pipeline_that.sh --check    # chỉ kiểm tra, không cài gì
# Chạy lại an toàn (bỏ qua bước đã xong). Không sửa .env – in ra việc cần làm.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT=".."
# Windows: luôn gọi python.exe (bash của WSL/PowerShell không tự thêm .exe như Git Bash)
if [[ -f .venv/Scripts/python.exe ]]; then PY=".venv/Scripts/python.exe"; else PY=".venv/bin/python"; fi
CHECK=0; [[ "${1:-}" == "--check" ]] && CHECK=1
ok()   { printf '  \033[32m✔\033[0m %s\n' "$*"; }
bad()  { printf '  \033[31m✘\033[0m %s\n' "$*"; TODO+=("$*"); }
TODO=()
[[ -f "$PY" ]] || { echo "Chưa có backend/.venv – tạo theo backend/README.md mục Chạy"; exit 1; }

echo "== 1. Thư viện AI (torch, ultralytics, pycocotools, scikit-learn)"
if ! "$PY" -c "import torch, ultralytics, pycocotools, sklearn, joblib" 2>/dev/null; then
  if [[ $CHECK -eq 0 ]]; then
    "$PY" -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu   # bản CPU (~200 MB)
    "$PY" -m pip install -e "$ROOT/pipeline[ai]"
  fi
fi
# qc-8.joblib được lưu bằng scikit-learn 1.6.1 → dùng đúng bản này (bản khác: cảnh báo InconsistentVersionWarning,
# có thể lệch kết quả Cổng C)
SK=$("$PY" -c "import sklearn;print(sklearn.__version__)" 2>/dev/null)
if [[ -n "$SK" && "$SK" != "1.6.1" && $CHECK -eq 0 ]]; then "$PY" -m pip install "scikit-learn==1.6.1"; fi
SK=$("$PY" -c "import sklearn;print(sklearn.__version__)" 2>/dev/null)
[[ "$SK" == "1.6.1" ]] && ok "scikit-learn 1.6.1 (khớp qc-8.joblib)" || bad "scikit-learn ${SK:-chưa cài} ≠ 1.6.1: $PY -m pip install scikit-learn==1.6.1"
"$PY" -c "import torch, ultralytics; print('    torch', torch.__version__, '· ultralytics', ultralytics.__version__)" 2>/dev/null \
  && ok "đã cài" || bad "thiếu thư viện AI: $PY -m pip install -e \"../pipeline[ai]\""

echo "== 2. Model v0 (dự phòng): YOLO-World gắn 8 lớp + SAM2 gốc"
if [[ ! -f "$ROOT/models/pretrained/yolov8s-worldv2-bdd8.pt" || ! -f "$ROOT/models/pretrained/sam2.1_t.pt" ]] && [[ $CHECK -eq 0 ]]; then
  (cd "$ROOT/pipeline" && "../backend/$PY" scripts/p1_download_models.py)   # tự tải CLIP lần đầu
fi
for f in yolov8s-worldv2-bdd8.pt sam2.1_t.pt; do
  [[ -f "$ROOT/models/pretrained/$f" ]] && ok "models/pretrained/$f" || bad "thiếu models/pretrained/$f (cd ../pipeline && ../backend/$PY scripts/p1_download_models.py)"
done

echo "== 3. Bộ model Pipeline chốt (experiments/results/gold_v0_v1.json)"
GOLD_PY="import json;d=json.load(open('$ROOT/experiments/results/gold_v0_v1.json',encoding='utf-8'));print(d.get('active','v0'),d.get('active_sam','-'),d.get('active_qc','-'))"
read -r ACT SAM QC < <("$PY" -c "$GOLD_PY" 2>/dev/null || python3 -c "$GOLD_PY" 2>/dev/null || python -c "$GOLD_PY")
echo "    active=$ACT · active_sam=$SAM · active_qc=$QC"
if [[ "$ACT" != "v0" ]]; then
  [[ -f "$ROOT/models/finetuned/$ACT.pt" ]] && ok "models/finetuned/$ACT.pt" || bad "thiếu models/finetuned/$ACT.pt (leader Pipeline gửi)"
  [[ -f "$ROOT/models/finetuned/sam_$ACT/sam2.1_t.pt" ]] && ok "models/finetuned/sam_$ACT/sam2.1_t.pt" || bad "thiếu models/finetuned/sam_$ACT/sam2.1_t.pt (leader gửi)"
fi
[[ "$QC" == "-" || -f "$ROOT/models/qc/$QC.joblib" ]] && ok "models/qc/$QC.joblib" || bad "thiếu models/qc/$QC.joblib (leader gửi) – thiếu thì Cổng C chạy theo luật"

echo "== 4. Ảnh để chạy"
N=$(ls "$ROOT/data/raw/bdd100k/images/10k/val" 2>/dev/null | wc -l)
[[ $N -gt 0 ]] && ok "BDD100K val: $N ảnh (dùng được --split experiment)" \
  || bad "chưa có BDD100K (data/raw/bdd100k/images/10k/val) – hoặc chép vài ảnh đường phố vào data/import/lo-thu/ rồi dùng --image-dir lo-thu"

echo "== 5. .env"
grep -q '^M26_FAKE_PIPELINE=0' "$ROOT/.env" && ok "M26_FAKE_PIPELINE=0" || bad "đặt M26_FAKE_PIPELINE=0 trong .env (rồi khởi động lại API)"

echo
if [[ ${#TODO[@]} -eq 0 ]]; then
  echo "SẴN SÀNG. Kiểm tra cả chuỗi qua API:  $PY -m scripts.smoke_pipeline --split experiment -n 5"
else
  echo "CÒN ${#TODO[@]} VIỆC:"; printf '  - %s\n' "${TODO[@]}"
  echo "Thiếu bộ v8 vẫn chạy thật được với v0 (Backend tự quay về v0, log có cảnh báo)."
fi
