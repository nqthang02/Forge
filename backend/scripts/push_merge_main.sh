#!/usr/bin/env bash
# Đẩy nhánh Backend lên GitHub rồi merge vào main (Backend do một người phụ trách).
#
# Chạy từ bất kỳ đâu trong repo (Windows: Git Bash):
#   bash backend/scripts/push_merge_main.sh                      # test → push nam → merge vào main → push main
#   bash backend/scripts/push_merge_main.sh -m "fix(backend): ..." # commit thay đổi đang có trước, rồi như trên
#   bash backend/scripts/push_merge_main.sh --skip-tests          # bỏ bước pytest (không khuyến khích)
#   bash backend/scripts/push_merge_main.sh --no-merge            # chỉ push nhánh, không merge
#
# Thứ tự: commit (nếu -m) → fetch + pull bản mới nhất (origin/nam, origin/main) → test trên bản đã gộp
#          → push nam → merge vào main → push main.
# Dừng ngay khi: không ở nhánh nam, còn thay đổi chưa commit (mà không có -m), có file bí mật bị stage,
# pull/gộp main mới bị xung đột (tự hủy, quay về trạng thái trước), test lỗi, hoặc main lệch với GitHub.
set -euo pipefail

BRANCH="nam"
MAIN="main"
REMOTE="origin"
MSG=""
RUN_TESTS=1
DO_MERGE=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    -m) MSG="$2"; shift 2 ;;
    --skip-tests) RUN_TESTS=0; shift ;;
    --no-merge) DO_MERGE=0; shift ;;
    -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
    *) echo "Tham số lạ: $1 (xem --help)"; exit 2 ;;
  esac
done

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
step() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
die()  { printf '\n\033[1;31mDỪNG: %s\033[0m\n' "$*"; exit 1; }

# ---------------------------------------------------------------- 1. kiểm tra
step "Kiểm tra nhánh và thay đổi"
git config user.email >/dev/null || die "git chưa có tên/email – git config --global user.name \"...\" && git config --global user.email \"...\""
CUR="$(git rev-parse --abbrev-ref HEAD)"
[[ "$CUR" == "$BRANCH" ]] || die "đang ở nhánh '$CUR', cần '$BRANCH' (git checkout $BRANCH)"

if [[ -n "$MSG" ]]; then
  # Không add 'Claude outputs/' và file bí mật; .gitignore lo .env, data/, models/
  git add -A -- . ':!Claude outputs'
  if git diff --cached --name-only | grep -Eiq '(^|/)\.env($|\.)|token|secret|\.pem$|\.key$'; then
    git diff --cached --name-only | grep -Ei '(^|/)\.env($|\.)|token|secret|\.pem$|\.key$' || true
    git reset -q
    die "có file giống bí mật trong danh sách commit (xem trên) – kiểm tra rồi chạy lại"
  fi
  if git diff --cached --quiet; then
    echo "Không có gì để commit."
  else
    git diff --cached --stat
    git commit -q -m "$MSG"
    echo "Đã commit: $(git log -1 --format='%h %s')"
  fi
fi

if ! git diff --quiet || ! git diff --cached --quiet; then
  git status --short
  die "còn thay đổi chưa commit – thêm -m \"thông điệp\" để commit luôn"
fi

# ---------------------------------------------------------------- 2. kéo bản mới nhất
step "Kéo bản mới nhất từ $REMOTE"
git fetch --prune "$REMOTE"

if git rev-parse -q --verify "refs/remotes/$REMOTE/$BRANCH" >/dev/null; then
  BEHIND=$(git rev-list --count "$BRANCH..$REMOTE/$BRANCH")
  if [[ "$BEHIND" -gt 0 ]]; then
    echo "$REMOTE/$BRANCH có $BEHIND commit mới (máy khác đã push):"
    git log --oneline "$BRANCH..$REMOTE/$BRANCH"
    git pull --no-rebase --no-edit "$REMOTE" "$BRANCH" \
      || { git merge --abort 2>/dev/null || true; die "xung đột khi pull $REMOTE/$BRANCH – gộp tay rồi chạy lại"; }
  else
    echo "$BRANCH đã có đủ commit của $REMOTE/$BRANCH."
  fi
else
  echo "$REMOTE/$BRANCH chưa tồn tại (lần push đầu)."
fi

NEW_MAIN=$(git rev-list --count "$BRANCH..$REMOTE/$MAIN")
if [[ "$NEW_MAIN" -gt 0 ]]; then
  echo "$REMOTE/$MAIN có $NEW_MAIN commit chưa có trong $BRANCH – gộp vào $BRANCH trước để test trên bản mới nhất:"
  git log --oneline "$BRANCH..$REMOTE/$MAIN"
  git merge --no-edit "$REMOTE/$MAIN" -m "Merge $REMOTE/$MAIN vao $BRANCH truoc khi dua len $MAIN" \
    || { git merge --abort 2>/dev/null || true
         die "xung đột giữa $BRANCH và $MAIN mới (thường do nhánh Pipeline vừa vào $MAIN).
      Gộp tay: git merge $REMOTE/$MAIN → sửa xung đột → git commit → chạy lại script"; }
else
  echo "$MAIN trên $REMOTE không có gì mới so với $BRANCH."
fi

# ---------------------------------------------------------------- 3. test (trên bản đã gộp)
if [[ $RUN_TESTS -eq 1 ]]; then
  step "Chạy test Backend (cần PostgreSQL đang chạy)"
  PY="backend/.venv/Scripts/python"; [[ -x "$PY" || -x "$PY.exe" ]] || PY="backend/.venv/bin/python"
  [[ -x "$PY" || -x "$PY.exe" ]] || die "không thấy backend/.venv – tạo venv theo backend/README.md hoặc dùng --skip-tests"
  (cd backend && "../$PY" -m pytest -q) || die "test lỗi – không push"
fi

# ---------------------------------------------------------------- 4. push nhánh
step "Push $BRANCH lên $REMOTE"
git push -u "$REMOTE" "$BRANCH"

[[ $DO_MERGE -eq 1 ]] || { step "Xong (không merge theo --no-merge)"; exit 0; }

# ---------------------------------------------------------------- 5. merge vào main
step "Merge $BRANCH vào $MAIN"
git fetch -q "$REMOTE"   # kiểm lại lần cuối: trong lúc chạy test có ai push main không
LATE=$(git rev-list --count "$BRANCH..$REMOTE/$MAIN")
[[ "$LATE" -eq 0 ]] || die "$REMOTE/$MAIN vừa có $LATE commit mới trong lúc chạy – chạy lại script để gộp và test lại"
trap 'git merge --abort 2>/dev/null || true; git checkout -q "$BRANCH" 2>/dev/null || true' ERR
git checkout -q "$MAIN"
git merge --ff-only -q "$REMOTE/$MAIN" || die "$MAIN ở máy có commit chưa push, lệch với $REMOTE/$MAIN – kiểm tra tay"
if ! git merge -q --no-ff --no-edit -m "Merge nhanh '$BRANCH' (Backend + DB) vao $MAIN" "$BRANCH"; then
  git merge --abort || true
  git checkout -q "$BRANCH"
  die "xung đột khi merge (thường do nhánh khác đã vào $MAIN trước) – merge tay: git checkout $MAIN && git merge $BRANCH"
fi
git push "$REMOTE" "$MAIN"
git checkout -q "$BRANCH"
trap - ERR

step "Xong"
echo "  $BRANCH: $(git rev-parse --short "$BRANCH")"
echo "  $MAIN  : $(git rev-parse --short "$MAIN") (đã push lên $REMOTE)"
