"""Phần 6 – chạy NHIỀU VÒNG cải tiến theo SƠ ĐỒ CHỐT 07/12 ("thêm fine-tune ở 3 điểm, gộp 5 ô").

Kho GT BDD100K chia 3 phần KHÔNG trùng ảnh:
  seed      = split train (1.500 ảnh có box + mask GT) → fine-tune v1, khởi động QC, ngưỡng Đỏ/Xanh
  pool      = ảnh đưa vào batch (GT chỉ dùng để chấm / mô phỏng người sửa)
  test vàng = gold_calib + gold_report (200 ảnh) → CHỈ đánh giá: không train, không chỉnh ngưỡng

GĐ0 (1 lần)   v0 = YOLO-World + SAM2 gốc → Fine-tune v1 (YOLO-World + decoder SAM2, box nhiễu ±5–10%) trên seed
               → đo v0 và v1 trên test vàng (dùng v1 chỉ khi tốt hơn) → Khởi động QC: chạy model trên seed,
               IoU < 0,7 = "sai" → qc-1 + ngưỡng Đỏ/Xanh (phân vị 30/70 của điểm ảnh cross-validation trên seed)
Vòng R:
  GĐ1  Tạo batch + kiểm tra: ảnh từ pool (vòng ≥ 2 ƯU TIÊN ẢNH KHÓ: điểm QC thấp nhất) → loại ảnh lỗi
  GĐ2  YOLO-World vK (ngưỡng thấp + lọc box nhỏ) → SAM2 vK → Cổng C (QC) → Xanh / Vàng / Đỏ
  GĐ3  NGƯỜI SỬA – MÔ PHỎNG bằng GT: Đỏ 100% + Vàng sửa; Xanh tự nhận, mẫu 5% → Cổng D
  GĐ4  Xuất dataset · Kho phản hồi (CHỈ nhãn người đã xác nhận: Đỏ, Vàng, mẫu kiểm tra)
       Học lại sau batch: YOLO-World + SAM2 (từ gốc, trên seed + nhãn đã xác nhận) + QC (seed + phản hồi)
       → v(K+1) chỉ được dùng khi tốt hơn trên test vàng → Báo cáo → vòng tiếp

08/12 – IDD (India Driving Dataset, đường đông xe máy giống VN): vòng ≥ --idd-from (mặc định 8) lấy batch từ pool
IDD (mặc định trọn 3.000 ảnh) và đi ĐỦ GĐ1→GĐ4 như mọi vòng (người sửa mô phỏng bằng GT IDD, chỉ học nhãn đã xác
nhận). Học lại = seed + MỌI nhãn đã xác nhận (BDD 7 vòng + IDD). Test IDD 300 ảnh (từ split val của IDD) CHỈ chấm.
Luật nhận khi có IDD: test vàng BDD không kém đi thật VÀ test IDD tốt hơn thật (khoảng tin cậy 90%).

Không có người thật nên KHÔNG có thời gian / click; chỉ đo khối lượng (ảnh, object phải sửa).
Sao lưu sau MỖI giai đoạn (ckpt/state.pkl + model) → --resume chạy tiếp ở Kaggle hoặc Colab.

    python scripts/p6_rounds.py prepare                         # máy local: pool + GT pool
    python scripts/p6_rounds.py extend                          # 07/12: + ảnh chưa dùng, test lớp khó
    python scripts/p6_rounds.py idd --src ../data/raw/idd       # 08/12: IDD → 3.000 ảnh pool IDD + 300 ảnh test IDD
    python scripts/p6_rounds.py run --rounds 4                  # GPU (runtime.device=cuda)
    python scripts/p6_rounds.py run --rounds 1 --smoke          # thử nhanh trên CPU
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import CLASSES, compute_miou, detect, load_config, qc_boxes, qc_masks, segment, to_coco, validate_images  # noqa: E402
from m26pipeline.config import DATA_DIR, FINETUNED_DIR, PROCESSED_DIR, QC_MODELS_DIR, RAW_BDD_DIR, REPO_ROOT, SPLITS_DIR  # noqa: E402
from m26pipeline.data.bdd100k import subset_coco  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402
from m26pipeline.metrics.miou import is_crowd, per_image_iou  # noqa: E402
from m26pipeline.training.qc_train import label_objects, train_qc  # noqa: E402
from m26pipeline.types import Box, ImageQC, category_id, to_dict  # noqa: E402

BATCH = 300
HARD = ["bicycle", "motorcycle", "rider", "train", "truck"]  # lớp khó = v0 < 0,3 (cố định để các vòng so được)
HARD_SHARE = 0.5  # vòng ≥ 2: tỉ lệ batch dành cho ảnh có lớp khó (theo dự đoán AI); vòng 2 dùng 0.6 → car sụt
WARM_FROM = 3     # từ vòng này: học TIẾP từ model đang dùng (vòng 1–2 học lại từ v0) – vẫn học lại TOÀN BỘ dữ liệu
WARM_LR = 4e-4    # tốc độ học YOLO-World khi học tiếp (≈ 1/2 mức tự chọn của ultralytics)
BOOT_N = 1000     # số lần lấy mẫu lại test vàng để biết chênh lệch là thật hay nhiễu
HARD_TEST_N = 160  # test LỚP KHÓ (07/12): ảnh 10K-train chưa dùng có rider/motorcycle/bicycle/train – chỉ chấm
SCAN_MAX = 1200    # vòng ≥ 2: chấm sơ bộ tối đa chừng này ảnh pool (ngẫu nhiên theo vòng) để chọn batch khó
TRAIN_DIR = RAW_BDD_DIR / "images" / "10k" / "train"
VAL_DIR = RAW_BDD_DIR / "images" / "10k" / "val"
IDD_DIR = DATA_DIR / "raw" / "idd_m26" / "images"   # ảnh IDD đã chuyển (JPEG rộng 1280, tên idd_*.jpg)
IDD_TRAIN_N, IDD_TEST_N = 3000, 300


def img_path(name: str) -> Path:
    """Ảnh train/pool: tên idd_* ở thư mục IDD, còn lại là ảnh BDD 10K-train."""
    return IDD_DIR / name if name.startswith("idd_") else TRAIN_DIR / name


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def jload(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def jsave(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- prepare (máy local)
def cmd_prepare(a) -> None:
    """pool = ảnh 10K-train có cả box instance (100K) lẫn mask GT, KHÔNG thuộc seed / test vàng."""
    det = jload(PROCESSED_DIR / "det_100k_train_coco.json")
    seg = jload(PROCESSED_DIR / "bdd_ins_seg_train_coco.json")
    seed = set(read_split(str(SPLITS_DIR), "train"))
    test = set(read_split(str(SPLITS_DIR), "gold_calib")) | set(read_split(str(SPLITS_DIR), "gold_report"))
    pool = sorted(({i["file_name"] for i in det["images"]} & {i["file_name"] for i in seg["images"]}) - seed - test)
    random.Random(42).shuffle(pool)
    (SPLITS_DIR / "pool.txt").write_text("\n".join(pool) + "\n", encoding="utf-8")
    (PROCESSED_DIR / "gt_coco_pool.json").write_text(json.dumps(subset_coco(seg, pool)), encoding="utf-8")
    (PROCESSED_DIR / "det_coco_pool.json").write_text(json.dumps(subset_coco(det, pool)), encoding="utf-8")
    print(f"seed {len(seed)} · pool {len(pool)} · test vàng {len(test)} → data/splits/pool.txt + gt_coco_pool / det_coco_pool")


def cmd_extend(a) -> None:
    """07/12: dùng nốt ảnh 10K-train chưa dùng (không có box 100K).
    - test LỚP KHÓ (gold_hard): HARD_TEST_N ảnh có rider/motorcycle/bicycle/train – CHỈ chấm điểm, không train/chỉnh.
    - phần còn lại NỐI VÀO CUỐI pool.txt (giữ nguyên thứ tự cũ → bản sao lưu các vòng trước vẫn đúng).
      Box của ảnh mới = khung bao vùng mask GT (bỏ vùng crowd và vùng quá nhỏ)."""
    seg = jload(PROCESSED_DIR / "bdd_ins_seg_train_coco.json")
    old_pool = read_split(str(SPLITS_DIR), "pool")
    if (SPLITS_DIR / "gold_hard.txt").is_file():
        raise SystemExit("Đã extend rồi (có data/splits/gold_hard.txt) – không chạy lại.")
    seed = set(read_split(str(SPLITS_DIR), "train"))
    used = seed | set(old_pool)
    cat = {c["id"]: c["name"] for c in seg["categories"]}
    fname = {i["id"]: i["file_name"] for i in seg["images"]}
    rare = {"rider", "motorcycle", "bicycle", "train"}
    has_rare = {fname[an["image_id"]] for an in seg["annotations"] if cat[an["category_id"]] in rare}
    fresh = sorted({i["file_name"] for i in seg["images"]} - used)
    rng = random.Random(42)
    cand = sorted(set(fresh) & has_rare)
    rng.shuffle(cand)
    hard = sorted(cand[:HARD_TEST_N])
    extra = sorted(set(fresh) - set(hard))
    rng.shuffle(extra)
    (SPLITS_DIR / "gold_hard.txt").write_text("\n".join(hard) + "\n", encoding="utf-8")
    (PROCESSED_DIR / "gt_coco_gold_hard.json").write_text(json.dumps(subset_coco(seg, hard)), encoding="utf-8")
    pool = old_pool + extra
    (SPLITS_DIR / "pool.txt").write_text("\n".join(pool) + "\n", encoding="utf-8")
    (PROCESSED_DIR / "gt_coco_pool.json").write_text(json.dumps(subset_coco(seg, pool)), encoding="utf-8")
    det_old = jload(PROCESSED_DIR / "det_coco_pool.json")
    gt_x = subset_coco(seg, extra)
    gt_x["annotations"] = [an for an in gt_x["annotations"] if not an.get("iscrowd")
                           and an["bbox"][2] >= 5 and an["bbox"][3] >= 5 and an.get("area", 1e9) >= 100]
    for an in gt_x["annotations"]:
        an["segmentation"] = []
    (PROCESSED_DIR / "det_coco_pool.json").write_text(json.dumps(_merge(det_old, gt_x)), encoding="utf-8")
    hc = {c: sum(1 for an in subset_coco(seg, hard)["annotations"] if cat[an["category_id"]] == c) for c in sorted(rare)}
    print(f"test lớp khó {len(hard)} ảnh (vùng: {hc}) · pool {len(old_pool)} + {len(extra)} = {len(pool)} ảnh")


def cmd_idd(a) -> None:
    """08/12: IDD Segmentation → pool IDD (IDD_TRAIN_N ảnh từ split train) + test IDD (IDD_TEST_N ảnh từ split val,
    CHỈ chấm). Chỉ lấy khung có vật thuộc 8 lớp; chọn ngẫu nhiên cố định (seed 42). Ảnh → JPEG rộng 1280 ở
    data/raw/idd_m26/images/; nhãn → data/processed/gt_coco_idd_{pool,test}.json; data/splits/idd_{pool,test}.txt."""
    from m26pipeline.data.idd import convert, find_root, has_objects, list_frames

    if (SPLITS_DIR / "idd_pool.txt").is_file() and not a.force:
        raise SystemExit("Đã chuẩn bị IDD rồi (data/splits/idd_pool.txt) – thêm --force để làm lại.")
    root = find_root(a.src)
    picks = {}
    for split, n in (("train", a.n_train), ("val", a.n_test)):
        frames = list_frames(root, split)
        ok = [f for f in frames if has_objects(jload(f["json"]))]
        random.Random(42).shuffle(ok)
        if len(ok) < n:
            raise SystemExit(f"IDD {split}: chỉ có {len(ok)} khung có vật thuộc 8 lớp (cần {n})")
        picks[split] = ok[:n]
        print(f"IDD {split}: {len(frames)} khung có nhãn · {len(ok)} có vật thuộc 8 lớp → lấy {n}", flush=True)
    out = {}
    for split, key in (("train", "pool"), ("val", "test")):
        t = time.time()
        coco = convert(picks[split], split, IDD_DIR)
        names = [im["file_name"] for im in coco["images"]]
        (SPLITS_DIR / f"idd_{key}.txt").write_text("\n".join(names) + "\n", encoding="utf-8")
        (PROCESSED_DIR / f"gt_coco_idd_{key}.json").write_text(json.dumps(coco), encoding="utf-8")
        cat = {c["id"]: c["name"] for c in coco["categories"]}
        cnt = {c: sum(1 for an in coco["annotations"] if cat[an["category_id"]] == c and not an["iscrowd"]) for c in CLASSES}
        out[key] = set(names)
        print(f"  idd_{key}: {len(names)} ảnh · {len(coco['annotations'])} vùng ({round(time.time() - t)} giây) · {cnt}",
              flush=True)
    assert not out["pool"] & out["test"], "RÒ DỮ LIỆU: pool IDD trùng test IDD"
    print(f"Xong → {IDD_DIR} + data/processed/gt_coco_idd_*.json + data/splits/idd_*.txt")


def det_from_gt(gt: dict) -> dict:
    """Box YOLO từ GT mask (như extend): bỏ crowd, vùng < 5 px hoặc diện tích < 100."""
    d = {**gt, "annotations": [dict(an, segmentation=[]) for an in gt["annotations"] if not is_crowd(an)
                               and an["bbox"][2] >= 5 and an["bbox"][3] >= 5 and an.get("area", 1e9) >= 100]}
    return d


def label_chunked(items: list[dict], gt: dict, wrong_iou: float, chunk: int = 200, n_features: int = 4):
    """label_objects theo từng phần `chunk` ảnh: GT mask giải nén từng phần (08/12 – batch 3.000 ảnh IDD giải nén một
    lần cần ≈20 GB RAM → Colab giết tiến trình). Kết quả y hệt gọi một lần."""
    info, Xs, ys = [], [], []
    for i in range(0, len(items), chunk):
        part = items[i:i + chunk]
        inf, X, y = label_objects(part, subset_coco(gt, [it["image"] for it in part]), wrong_iou, n_features=n_features)
        info += inf
        Xs.append(X)
        ys.append(y)
    return info, (np.concatenate(Xs) if Xs else np.zeros((0, n_features))), (np.concatenate(ys) if ys else np.zeros(0, int))


def link_images(names: list[str], dst: Path) -> Path:
    """Gom ảnh BDD + IDD vào 1 thư mục (liên kết cứng; không được thì chép) cho finetune (nhận 1 images_dir)."""
    dst.mkdir(parents=True, exist_ok=True)
    for n in names:
        d = dst / n
        if not d.exists():
            try:
                os.link(img_path(n), d)
            except OSError:
                shutil.copy2(img_path(n), d)
    return dst


def sam_samples(gt: dict) -> list:
    """Mẫu train decoder SAM2 từ GT mask, ảnh BDD và IDD ở 2 thư mục khác nhau."""
    from m26pipeline.training.sam_finetune import samples_from_coco

    idd = [im["file_name"] for im in gt["images"] if im["file_name"].startswith("idd_")]
    bdd = [im["file_name"] for im in gt["images"] if not im["file_name"].startswith("idd_")]
    out = samples_from_coco(subset_coco(gt, bdd), str(TRAIN_DIR)) if bdd else []
    return out + (samples_from_coco(subset_coco(gt, idd), str(IDD_DIR)) if idd else [])


# ---------------------------------------------------------------- tiện ích pipeline
def run_images(paths: list[Path], ver: str, tag: str = "") -> list[dict]:
    """GĐ2 (YOLO-World ver → Cổng B → SAM2 ver) → [{"image","size","objects","path"}]."""
    from PIL import Image

    out = []
    for i, p in enumerate(paths, 1):
        with Image.open(p) as im:
            w, h = im.size
        masks = segment(str(p), qc_boxes(detect(str(p), ver, CLASSES), (h, w)), sam_version=ver)
        out.append({"image": p.name, "size": [h, w], "objects": to_dict(masks), "path": str(p)})
        if i % 100 == 0:
            print(f"    {tag}{ver}: {i}/{len(paths)} ảnh", flush=True)
    return out


def _masks(it: dict):
    from m26pipeline.types import RLE, MaskResult

    return [MaskResult(**{**o, "mask": RLE(**o["mask"])}) for o in it["objects"]]


def gate_c(items: list[dict], qc: str, thr: dict) -> dict[str, ImageQC]:
    cfg = {**load_config()["qc_masks"], **thr}
    return {it["image"]: qc_masks(it["image"], _masks(it), [], cfg, qc_model=qc, image_path=it["path"]) for it in items}


def ai_coco(items: list[dict]) -> dict:
    qcs = [ImageQC(it["image"], "green", 1.0, _masks(it)) for it in items]
    return to_coco(qcs, {q.image_id: q.image_id for q in qcs}, CLASSES, {it["image"]: tuple(it["size"]) for it in items})


def img_miou(items: list[dict], gt: dict) -> dict[str, float]:
    return {n: float(np.mean(list(d.values()))) for n, d in per_image_iou(ai_coco(items), gt).items() if d}


def oracle_miou(paths: list[Path], gt: dict, ver: str) -> float:
    """Chất lượng riêng của SAM2 ver: box GT → mask → mIoU (không phụ thuộc YOLO-World)."""
    names = {c["id"]: c["name"] for c in gt["categories"]}
    by: dict[int, list] = {}
    for an in gt["annotations"]:
        if not an.get("iscrowd"):
            by.setdefault(an["image_id"], []).append(an)
    idx = {im["file_name"]: im for im in gt["images"]}
    items = []
    for p in paths:
        im = idx[p.name]
        boxes = [Box(names[an["category_id"]], list(map(float, an["bbox"])), 1.0) for an in by.get(im["id"], [])]
        items.append({"image": p.name, "size": [im["height"], im["width"]], "path": str(p),
                      "objects": to_dict(segment(str(p), boxes, sam_version=ver))})
    return round(compute_miou(ai_coco(items), gt).miou, 4)


def card(items: list[dict], gt: dict, paths: list[Path], ver: str) -> dict:
    r = compute_miou(ai_coco(items), gt)
    pc = {k: round(v, 4) for k, v in r.per_class.items()}
    return {"miou": round(r.miou, 4), "hard_miou": round(float(np.mean([pc.get(k, 0.0) for k in HARD])), 4),
            "classes_found": sum(pc.get(c, 0) > 0 for c in CLASSES), "sam_oracle_miou": oracle_miou(paths, gt, ver),
            "per_class": pc}


def accept(cur: dict, prev: dict, base: dict) -> tuple[bool, str]:
    """Quy tắc "theo cả quá trình": không sụt quá 0,02 tổng (và hơn v0) VÀ lớp khó không sụt quá 0,02 (chống "quên"
    ca khó, thêm từ vòng 2 – 07/12) VÀ (tổng tăng HOẶC ca khó tốt hơn)."""
    if cur["miou"] < prev["miou"] - 0.02 or cur["miou"] <= base["miou"]:
        return False, "mIoU tổng sụt quá 0,02 hoặc không hơn v0"
    if cur["hard_miou"] < prev["hard_miou"] - 0.02:
        return False, "mIoU lớp khó sụt quá 0,02 (model quên ca khó)"
    if cur["miou"] > prev["miou"]:
        return True, "mIoU tổng tăng"
    if cur["hard_miou"] > prev["hard_miou"] or cur["classes_found"] > prev["classes_found"]:
        return True, "tổng giảm nhẹ nhưng ca khó tốt hơn"
    return False, "không tiến bộ ở chỉ số nào"


def _scores(per_img: dict[str, dict[str, float]], names: list[str]) -> dict[str, float]:
    """mIoU tổng (TB theo ảnh), theo lớp (TB trên ảnh có lớp đó), lớp khó – cùng định nghĩa với compute_miou/card."""
    img = [float(np.mean(list(per_img[n].values()))) for n in names if per_img.get(n)]
    by: dict[str, list[float]] = {}
    for n in names:
        for c, v in per_img.get(n, {}).items():
            by.setdefault(c, []).append(v)
    pc = {c: float(np.mean(by[c])) if by.get(c) else 0.0 for c in CLASSES}
    return {"miou": float(np.mean(img)) if img else 0.0, "hard_miou": float(np.mean([pc[c] for c in HARD])), **pc}


def _boot(pa: dict, pb: dict, keys: list[str], seed: int = 42) -> dict:
    names = sorted(set(pa) & set(pb))
    rng = np.random.default_rng(seed)
    sa, sb = _scores(pa, names), _scores(pb, names)
    draws = {k: [] for k in keys}
    for _ in range(BOOT_N):
        smp = [names[i] for i in rng.integers(0, len(names), len(names))]
        da, db = _scores(pa, smp), _scores(pb, smp)
        for k in keys:
            draws[k].append(da[k] - db[k])
    return {k: [round(sa[k] - sb[k], 4), round(float(np.percentile(draws[k], 5)), 4),
                round(float(np.percentile(draws[k], 95)), 4)] for k in keys}  # [điểm, cận dưới, cận trên]


def accept_boot(cur_items: list[dict], prev_items: list[dict], gt: dict, cur: dict, prev: dict, base: dict,
                hard_pair: tuple | None = None, idd_pair: tuple | None = None, idd_only: bool = True) -> tuple[bool, str, dict]:
    """Luật nhận model CÓ KIỂM CHỨNG NHIỄU (từ vòng 3, 07/12): lấy mẫu lại ảnh test vàng BOOT_N lần (ghép cặp 2 model
    trên cùng ảnh) → khoảng tin cậy 90% của chênh lệch. "Tốt hơn thật" = cận dưới > 0; "kém đi thật" = cận trên < 0
    VÀ sụt quá ngưỡng (tổng/lớp khó 0,01; từng lớp 0,05). Nhận khi: hơn v0, không chỉ số nào kém đi thật trên MỌI tập
    test được chấm, và có ít nhất 1 chỉ số chính tốt hơn thật (hoặc bắt thêm lớp).
    - idd_only=True (vòng thuần IDD, vd vòng 8–9): bắt buộc test IDD tốt hơn thật.
    - idd_only=False (vòng cân bằng lại BDD+IDD, vd vòng 10): kiểm chống sụt cả 3 tập test (BDD vàng, lớp khó 160,
      test IDD) và nhận khi tốt hơn thật ở BDD HOẶC lớp khó HOẶC test IDD."""
    pa, pb = per_image_iou(ai_coco(cur_items), gt), per_image_iou(ai_coco(prev_items), gt)
    keys = ["miou", "hard_miou", *CLASSES]
    ci = _boot(pa, pb, keys)
    if hard_pair:  # test LỚP KHÓ (07/12): nhiều ảnh lớp hiếm hơn hẳn test vàng → kết luận lớp khó chắc hơn
        hc, hp, hg = hard_pair
        hb = _boot(per_image_iou(ai_coco(hc), hg), per_image_iou(ai_coco(hp), hg), ["hard_miou", *HARD])
        ci.update({f"hardset_{k}": v for k, v in hb.items()})
    if idd_pair:  # test IDD (08/12): chống sụt trên test IDD + kiểm tra tiến bộ miền đường đông xe máy
        ic, ip, ig = idd_pair
        ib = _boot(per_image_iou(ai_coco(ic), ig), per_image_iou(ai_coco(ip), ig), ["miou", "hard_miou", *HARD])
        ci.update({f"idd_{k}": v for k, v in ib.items()})
    if cur["miou"] <= base["miou"]:
        return False, "không hơn v0", ci
    tight = ("miou", "hard_miou", "hardset_hard_miou", "idd_miou", "idd_hard_miou")
    worse = [k for k in ci if ci[k][2] < 0 and ci[k][0] < -(0.01 if k in tight else 0.05)]
    if worse:
        return False, f"kém đi thật (ngoài mức nhiễu) ở: {', '.join(worse)}", ci
    if idd_pair and idd_only:
        if ci["idd_miou"][1] > 0:
            return True, "test IDD tốt hơn thật (ngoài mức nhiễu), test vàng BDD không kém đi", ci
        if ci["idd_hard_miou"][1] > 0:
            return True, "lớp khó trên test IDD tốt hơn thật, test vàng BDD không kém đi", ci
        return False, "test IDD chưa tốt hơn thật (trong mức nhiễu) → giữ model cũ", ci
    if ci["miou"][1] > 0:
        return True, "mIoU tổng BDD tốt hơn thật (ngoài mức nhiễu), không chỉ số nào kém đi", ci
    if ci["hard_miou"][1] > 0 or ci.get("hardset_hard_miou", [0, 0])[1] > 0:
        return True, "lớp khó BDD tốt hơn thật (ngoài mức nhiễu), không chỉ số nào kém đi", ci
    if idd_pair and (ci["idd_miou"][1] > 0 or ci["idd_hard_miou"][1] > 0):
        return True, "test IDD tốt hơn thật (ngoài mức nhiễu), BDD vàng & lớp khó không kém đi", ci
    if cur["classes_found"] > prev["classes_found"]:
        return True, "bắt thêm lớp mới, không chỉ số nào kém đi", ci
    return False, "chưa đủ bằng chứng tiến bộ (chênh lệch nằm trong mức nhiễu) → giữ model cũ", ci


def risk_report(items: list[dict], qcs: dict[str, ImageQC], gt: dict) -> dict:
    """Tỉ lệ Đỏ/Vàng/Xanh + mIoU thật theo màu + tỉ lệ ảnh XẤU THẬT (mIoU ảnh < 0,5, không phụ thuộc QC)."""
    im = img_miou(items, gt)
    n = max(1, len(items))
    out = {"images": len(items), "truly_bad_pct": round(100 * sum(v < 0.5 for v in im.values()) / max(1, len(im)), 1)}
    for risk in ("red", "yellow", "green"):
        names = [k for k, q in qcs.items() if q.risk == risk]
        vals = [im[k] for k in names if k in im]
        out[risk] = {"images": len(names), "pct": round(100 * len(names) / n, 1),
                     "miou": round(float(np.mean(vals)), 4) if vals else None}
    out["need_human_pct"] = round(out["red"]["pct"] + out["yellow"]["pct"], 1)
    return out


def boxes_coco(entries: list[tuple[str, int, int, list[tuple[str, list[float]]]]]) -> dict:
    images, anns = [], []
    for name, h, w, objs in entries:
        iid = len(images) + 1
        images.append({"id": iid, "file_name": name, "height": h, "width": w})
        for lab, b in objs:
            anns.append({"id": len(anns) + 1, "image_id": iid, "category_id": category_id(lab), "bbox": b,
                         "area": b[2] * b[3], "iscrowd": 0, "segmentation": []})
    return {"images": images, "annotations": anns,
            "categories": [{"id": category_id(c), "name": c, "supercategory": ""} for c in CLASSES]}


def _merge(*cocos: dict) -> dict:
    out = {"images": [], "annotations": [], "categories": cocos[0]["categories"]}
    for src in cocos:
        idmap = {}
        for im in src["images"]:
            idmap[im["id"]] = len(out["images"]) + 1
            out["images"].append({**im, "id": idmap[im["id"]]})
        for an in src["annotations"]:
            out["annotations"].append({**an, "id": len(out["annotations"]) + 1, "image_id": idmap[an["image_id"]]})
    return out


def seed_thresholds(info: list[dict], cv_prob: list[float]) -> dict:
    """Ngưỡng Đỏ/Xanh từ seed: điểm ảnh = 1 − trung bình P(sai) cross-validation; phân vị 30/70 (không dùng test vàng)."""
    per: dict[str, list[float]] = {}
    for o, p in zip(info, cv_prob):
        per.setdefault(o["image"], []).append(p)
    scores = [1 - float(np.mean(v)) for v in per.values()]
    lo, hi = np.percentile(scores, [30, 70])
    return {"learned_red_below": round(float(lo), 4), "learned_green_from": round(float(hi), 4)}


# ---------------------------------------------------------------- run
def cmd_run(a) -> None:
    from m26pipeline import finetune
    from m26pipeline.training.sam_finetune import finetune_sam, samples_from_coco

    cfg_all = load_config()
    wrong_iou = float(cfg_all["qc_masks"]["wrong_iou"])
    tag = "smoke_" if a.smoke else ""
    out_dir = Path(a.out) if a.out else REPO_ROOT / "experiments" / "results" / "rounds"
    runs = Path(a.runs) if a.runs else out_dir.parent / "_runs"
    sm = a.smoke
    # --- kho GT: seed / pool / test vàng
    seed_names = read_split(str(SPLITS_DIR), "train")[: (6 if sm else None)]
    seed_paths = [TRAIN_DIR / n for n in seed_names]
    seed_det = subset_coco(jload(PROCESSED_DIR / "det_100k_train_coco.json"), seed_names)
    seed_gt = subset_coco(jload(PROCESSED_DIR / "gt_coco_train.json"), seed_names)
    pool_all = read_split(str(SPLITS_DIR), "pool")[: (12 if sm else None)]
    gt_pool, det_pool = jload(PROCESSED_DIR / "gt_coco_pool.json"), jload(PROCESSED_DIR / "det_coco_pool.json")
    test_names = (read_split(str(SPLITS_DIR), "gold_calib") + read_split(str(SPLITS_DIR), "gold_report"))[: (3 if sm else None)]
    test_paths = [VAL_DIR / n for n in test_names]
    gt_test = subset_coco(_merge(jload(PROCESSED_DIR / "gt_coco_gold_calib.json"),
                                 jload(PROCESSED_DIR / "gt_coco_gold_report.json")), test_names)
    test_set = set(test_names)
    hard_names = (read_split(str(SPLITS_DIR), "gold_hard") if (SPLITS_DIR / "gold_hard.txt").is_file() else [])[: (3 if sm else None)]
    hard_paths = [TRAIN_DIR / n for n in hard_names]
    gt_hard = subset_coco(jload(PROCESSED_DIR / "gt_coco_gold_hard.json"), hard_names) if hard_names else None
    has_idd = (SPLITS_DIR / "idd_pool.txt").is_file()
    # 08/12: pool IDD có thể nạp nhiều đợt: idd_pool.txt (đợt 1, 3.000 ảnh) + idd_pool2.txt (đợt 2, 2.000 ảnh mới)…
    # Ảnh đã dùng ở vòng trước nằm trong S["used"] → vòng sau tự lấy phần mới.
    idd_parts = ["idd_pool"] + sorted((p.stem for p in SPLITS_DIR.glob("idd_pool[0-9]*.txt")),
                                      key=lambda s: int(s[len("idd_pool"):])) if has_idd else []
    idd_pool, gt_idd_pool = [], None
    for part in idd_parts:
        names = read_split(str(SPLITS_DIR), part)[: (8 if sm else None)]
        g = subset_coco(jload(PROCESSED_DIR / f"gt_coco_{part}.json"), names)
        assert not set(names) & set(idd_pool), f"{part} trùng đợt IDD trước"
        idd_pool += names
        gt_idd_pool = g if gt_idd_pool is None else _merge(gt_idd_pool, g)
    idd_test_names = read_split(str(SPLITS_DIR), "idd_test")[: (3 if sm else None)] if has_idd else []
    idd_test_paths = [IDD_DIR / n for n in idd_test_names]
    gt_idd_test = subset_coco(jload(PROCESSED_DIR / "gt_coco_idd_test.json"), idd_test_names) if has_idd else None
    if has_idd:  # GT pool IDD gộp vào kho GT pool (người sửa mô phỏng + học lại dùng chung 1 đường)
        gt_pool, det_pool = _merge(gt_pool, gt_idd_pool), _merge(det_pool, det_from_gt(gt_idd_pool))
        assert not set(idd_test_names) & (set(idd_pool) | set(seed_names) | set(pool_all)), "RÒ DỮ LIỆU: test IDD trùng dữ liệu train"
        assert not set(idd_pool) & set(pool_all), "pool IDD trùng pool BDD"
        print(f"IDD: pool {len(idd_pool)} ảnh ({' + '.join(idd_parts)}) (vòng ≥ {a.idd_from}) · test IDD {len(idd_test_names)} ảnh (chỉ chấm)", flush=True)
    forbidden = test_set | set(hard_names) | set(idd_test_names)  # Cổng A: ảnh test không bao giờ vào batch
    assert not (set(seed_names) | set(pool_all)) & set(hard_names), "RÒ DỮ LIỆU: seed/pool trùng test lớp khó"
    assert not (set(seed_names) | set(pool_all)) & test_set, "RÒ DỮ LIỆU: seed/pool trùng test vàng"
    assert not set(seed_names) & set(pool_all), "seed trùng pool"
    batch_n = 4 if sm else a.bdd_batch
    det_by_name = {i["file_name"]: i for i in det_pool["images"]}
    det_by_img: dict[int, list] = {}
    for an in det_pool["annotations"]:
        det_by_img.setdefault(an["image_id"], []).append(an)
    cat_name = {c["id"]: c["name"] for c in det_pool["categories"]}
    yolo_kw = dict(epochs=a.epochs, imgsz=a.imgsz, batch=a.batch)

    t0 = time.time()
    ck = Path(a.ckpt) if a.ckpt else out_dir / "ckpt"
    S = load_ckpt(ck) if a.resume else None
    if S:
        print(f"[KHÔI PHỤC] từ {ck}: đã xong {S['done']}", flush=True)
    else:
        S = {"done": [], "fb_X": [], "fb_y": [], "confirmed": [], "used": [], "history": [], "cur": {}, "test_items": {},
             "cards": {}}

    def step(key: str) -> bool:
        return key not in S["done"]

    def save(key: str) -> None:
        S["done"].append(key)
        save_ckpt(ck, S, tag)
        print(f"  [sao lưu] {key} ({round((time.time() - t0) / 60, 1)} phút)", flush=True)
        if os.environ.get("M26_TEST_CRASH_AFTER") == key:  # chỉ để test khôi phục
            raise SystemExit(f"[TEST] dừng giả sau {key}")

    def det_entries(file_names: list[str]) -> list:
        ent = []
        for n in file_names:
            im = det_by_name[n]
            ent.append((n, im["height"], im["width"], [(cat_name[x["category_id"]], x["bbox"]) for x in det_by_img.get(im["id"], [])]))
        return ent

    def learn_yolo(ver: str, extra_det: list, base: str = "v0") -> None:
        """Fine-tune YOLO-World trên seed (+ TOÀN BỘ nhãn người đã xác nhận), xuất phát từ `base`."""
        warm = base != "v0"
        kw = dict(yolo_kw, epochs=a.warm_epochs, optimizer="AdamW", lr0=WARM_LR, warmup_epochs=1, patience=10) if warm else yolo_kw
        train_coco = _merge(seed_det, boxes_coco(extra_det)) if extra_det else seed_det
        tc = out_dir / f"train_{ver}_coco.json"
        tc.parent.mkdir(parents=True, exist_ok=True)
        tc.write_text(json.dumps(train_coco), encoding="utf-8")
        print(f"  fine-tune YOLO-World {ver} từ {base}: {len(train_coco['images'])} ảnh, {kw['epochs']} epoch", flush=True)
        tr_names = [im["file_name"] for im in train_coco["images"]]
        img_dir = link_images(tr_names, runs / f"imgs_{ver}") if any(n.startswith("idd_") for n in tr_names) else TRAIN_DIR
        best = finetune(str(tc), base, str(runs / f"yolo_{ver}"), images_dir=str(img_dir), **kw)
        FINETUNED_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy(best, FINETUNED_DIR / f"{ver}.pt")

    def learn_sam(ver: str, extra_gt: dict | None, base: str = "v0") -> None:
        """Fine-tune decoder SAM2 trên seed (+ TOÀN BỘ nhãn người đã xác nhận), xuất phát từ `base`."""
        samples = samples_from_coco(seed_gt, str(TRAIN_DIR))
        if extra_gt and extra_gt["images"]:
            samples += sam_samples(extra_gt)
        print(f"  fine-tune decoder SAM2 {ver} từ {base}: {len(samples)} ảnh, {a.sam_epochs} epoch", flush=True)
        finetune_sam(samples, ver, base, epochs=a.sam_epochs, log_every=10 if sm else 500)

    def learn(ver: str, extra_det: list, extra_gt: dict | None, base: str = "v0") -> None:
        learn_yolo(ver, extra_det, base=base)
        learn_sam(ver, extra_gt, base=base)

    def eval_hard(ver: str) -> None:
        """Chấm thêm trên test LỚP KHÓ (nếu có; chỉ chấm). Gọi lại an toàn: đã chấm thì bỏ qua."""
        S.setdefault("hard_items", {})
        if not hard_names or ver in S["hard_items"]:
            return
        S["hard_items"][ver] = run_images(hard_paths, ver, "test lớp khó ")
        r = compute_miou(ai_coco(S["hard_items"][ver]), gt_hard)
        pc = {c: round(r.per_class.get(c, 0.0), 4) for c in HARD}
        S["cards"][ver]["hard_set"] = {"images": len(hard_names), "hard_miou": round(float(np.mean(list(pc.values()))), 4),
                                       "miou": round(r.miou, 4), "per_class": pc}
        print(f"  {ver} trên test lớp khó ({len(hard_names)} ảnh): lớp khó {S['cards'][ver]['hard_set']['hard_miou']} "
              f"· {pc}", flush=True)

    def eval_idd(ver: str) -> None:
        """Chấm thêm trên test IDD (nếu có; chỉ chấm). Gọi lại an toàn: đã chấm thì bỏ qua."""
        S.setdefault("idd_items", {})
        if not has_idd or ver in S["idd_items"]:
            return
        S["idd_items"][ver] = run_images(idd_test_paths, ver, "test IDD ")
        r = compute_miou(ai_coco(S["idd_items"][ver]), gt_idd_test)
        pc = {c: round(r.per_class.get(c, 0.0), 4) for c in CLASSES}
        S["cards"][ver]["idd_set"] = {"images": len(idd_test_names), "miou": round(r.miou, 4),
                                      "hard_miou": round(float(np.mean([pc[c] for c in HARD])), 4), "per_class": pc}
        c = S["cards"][ver]["idd_set"]
        print(f"  {ver} trên test IDD ({len(idd_test_names)} ảnh): mIoU {c['miou']} · lớp khó {c['hard_miou']} · {pc}", flush=True)

    def evaluate(ver: str) -> None:
        S["test_items"][ver] = run_images(test_paths, ver, "test vàng ")
        S["cards"][ver] = card(S["test_items"][ver], gt_test, test_paths, ver)
        c = S["cards"][ver]
        print(f"  thẻ điểm {ver} (test vàng {len(test_paths)} ảnh): mIoU {c['miou']} · lớp khó {c['hard_miou']} · "
              f"{c['classes_found']}/8 lớp · SAM2 oracle {c['sam_oracle_miou']}", flush=True)
        eval_hard(ver)
        eval_idd(ver)

    # ================= GĐ0 – chuẩn bị (1 lần)
    if step("gd0_v0"):
        print(f"== GĐ0 · seed {len(seed_names)} · pool {len(pool_all)} · test vàng {len(test_names)}", flush=True)
        evaluate("v0")
        S["base"], S["active"] = S["cards"]["v0"], "v0"
        save("gd0_v0")
    if step("gd0_finetune"):
        print("== GĐ0 · Fine-tune v1 (YOLO-World + decoder SAM2) trên seed", flush=True)
        learn(f"{tag}v1", [], None)
        S["pending"] = f"{tag}v1"
        save("gd0_finetune")
    if step("gd0_eval"):
        v1 = f"{tag}v1"
        evaluate(v1)
        ok, why = accept(S["cards"][v1], S["cards"]["v0"], {"miou": -1})
        S["gd0"] = {"v1_card": S["cards"][v1], "v1_accepted": ok, "reason": why}
        print(f"  v1 vs v0 → {'DÙNG v1' if ok else 'GIỮ v0'} ({why})", flush=True)
        if ok:
            S["active"] = v1
        S["pending"] = None
        save("gd0_eval")
    if step("gd0_qc"):
        print(f"== GĐ0 · Khởi động QC: chạy {S['active']} trên seed, IoU < {wrong_iou} = sai", flush=True)
        seed_items = run_images(seed_paths, S["active"], "seed ")
        info, X, y = label_objects(seed_items, seed_gt, wrong_iou)
        S["qc"] = f"{tag}qc-1"
        st = train_qc(X, y, S["qc"])
        S["seed_X"], S["seed_y"] = X, y
        S["thr"] = seed_thresholds(info, st["cv_prob"])
        ti = S["test_items"][S["active"]]
        h0 = {"round": 0, "model": S["active"], "qc_model": S["qc"], "qc_auc_cv": st["auc_cv"],
              "qc_wrong_rate_seed": st["wrong_rate"], "thresholds_from_seed": S["thr"], **S["gd0"],
              "card": S["cards"][S["active"]], "v0_card": S["cards"]["v0"],
              "test_risk": risk_report(ti, gate_c(ti, S["qc"], S["thr"]), gt_test)}
        S["history"] = [h0]
        jsave(out_dir / "round_0.json", h0)
        print(json.dumps({k: h0[k] for k in ("qc_auc_cv", "thresholds_from_seed", "test_risk")}, ensure_ascii=False))
        write_summary(out_dir, S)
        save("gd0_qc")

    # bù thư mục VongN cho các vòng đã xong trước đây (chỉ chép file còn thiếu)
    for h in S["history"]:
        if h["round"] >= 1:
            snapshot_round(out_dir, h["round"], tag, ck)

    # ================= các vòng
    for R in range(1, a.rounds + 1):
        k = lambda st: f"r{R}_{st}"  # noqa: E731
        C = S["cur"]
        used = set(S["used"])
        on_idd = has_idd and R >= a.idd_from and (a.idd_to <= 0 or R <= a.idd_to)  # 09/12: hỗ trợ quay lại pool BDD sau vòng idd_to
        remaining = [n for n in (idd_pool if on_idd else pool_all) if n not in used]
        r_batch = (min(a.idd_batch, 8) if sm else a.idd_batch) if on_idd else batch_n
        if step(k("gd1")):  # GĐ1 – tạo batch + kiểm tra (vòng ≥ 2 ưu tiên ảnh khó)
            if not remaining:
                print(f"[HẾT POOL] dừng sau vòng {R - 1}", flush=True)
                break
            print(f"\n== VÒNG {R}: model {S['active']}, QC {S['qc']} · pool {'IDD' if on_idd else 'BDD'} còn {len(remaining)}",
                  flush=True)
            v = validate_images([str(img_path(n)) for n in remaining], forbidden_names=forbidden)
            valid = [Path(p) for p in v.valid]
            C.clear()
            if len(valid) <= r_batch:  # batch = trọn phần còn lại (vòng IDD: cả 3.000 ảnh) → không cần chọn
                C["paths"], C["items"] = valid, None
                how = f"toàn bộ {len(valid)} ảnh hợp lệ còn lại của pool {'IDD' if on_idd else 'BDD'}"
            elif R == 1:
                C["paths"], C["items"], how = valid[:batch_n], None, "ngẫu nhiên (vòng đầu)"
            else:
                if len(valid) > SCAN_MAX:  # pool lớn (07/12: +3.864 ảnh) → chấm sơ bộ một mẫu ngẫu nhiên cố định theo vòng
                    valid = sorted(random.Random(1000 + R).sample(valid, SCAN_MAX))
                scan = run_images(valid, S["active"], "chấm sơ bộ pool ")
                qs = gate_c(scan, S["qc"], S["thr"])
                scan.sort(key=lambda it: qs[it["image"]].score)  # điểm thấp = khó trước
                # Ưu tiên LỚP KHÓ (07/12): ~60% batch = ảnh AI thấy lớp khó (theo dự đoán, không nhìn GT), điểm QC thấp
                # trước; phần còn lại = ảnh điểm QC thấp nhất bất kể lớp.
                has_hard = [it for it in scan if any(o["label"] in HARD for o in it["objects"])]
                pick = has_hard[: int(r_batch * HARD_SHARE)]
                chosen = {it["image"] for it in pick}
                pick += [it for it in scan if it["image"] not in chosen][: r_batch - len(pick)]
                C["items"] = pick
                C["paths"] = [Path(it["path"]) for it in C["items"]]
                how = (f"ưu tiên lớp khó ({min(len(has_hard), int(r_batch * HARD_SHARE))} ảnh có {'/'.join(HARD)}) "
                       f"+ ảnh khó (điểm QC thấp nhất)")
            C["rec"] = {"round": R, "model_in": S["active"], "qc_in": S["qc"], "started": now(),
                        "gd1": {"pool_left": len(remaining), "valid": len(valid), "batch": len(C["paths"]),
                                "rejected": v.invalid, "selection": how}}
            save(k("gd1"))
        if "rec" not in C:
            continue  # vòng này đã xong trọn (khôi phục)
        rec, paths = C["rec"], C["paths"]
        names = [p.name for p in paths]
        gt_b = subset_coco(gt_pool, names)
        if step(k("gd2")):  # GĐ2 – YOLO-World → SAM2 → Cổng C
            if C.get("items") is None:
                C["items"] = run_images(paths, S["active"], "batch ")
            C["qcs"] = gate_c(C["items"], S["qc"], S["thr"])
            rec["gd2"] = risk_report(C["items"], C["qcs"], gt_b)
            rec["gd2"]["objects"] = sum(len(it["objects"]) for it in C["items"])
            save(k("gd2"))
        if step(k("gd3")):  # GĐ3 – người sửa (mô phỏng) + Cổng D
            confirmed, green_ok = [], []
            fixed_wrong = gs_wrong = gs_obj = ga_wrong = ga_obj = 0
            # so với GT MỘT lần cho cả batch (trước: gọi từng ảnh → giải nén GT cả batch 300 lần, GĐ3 ~30–45 phút)
            info_b, X_b, y_b = label_chunked(C["items"], gt_b, wrong_iou)
            img_of = np.array([d["image"] for d in info_b])
            lab = {it["image"]: (X_b[img_of == it["image"]].reshape(-1, 4), y_b[img_of == it["image"]])
                   for it in C["items"]}
            # Cổng D: duyệt mẫu Xanh trước; mẫu lỗi quá mức → người duyệt mở rộng, duyệt + sửa TOÀN BỘ Xanh của batch
            for it in C["items"]:
                q = C["qcs"][it["image"]]
                if q.risk == "green" and q.in_review_sample:
                    yi = lab[it["image"]][1]
                    gs_wrong, gs_obj = gs_wrong + int(yi.sum()), gs_obj + len(yi)
            alert = 100 * gs_wrong / max(1, gs_obj) > float(cfg_all["review"]["green_error_alert"]) * 100
            for it in C["items"]:
                q = C["qcs"][it["image"]]
                Xi, yi = lab[it["image"]]
                if q.risk in ("red", "yellow") or q.in_review_sample or alert:
                    confirmed.append(it["image"])
                    fixed_wrong += int(yi.sum())
                    S["fb_X"].append(Xi)
                    S["fb_y"].append(yi)
                else:
                    green_ok.append(it)
                    ga_wrong, ga_obj = ga_wrong + int(yi.sum()), ga_obj + len(yi)
            S["confirmed"] += confirmed
            S["used"] += names
            rec["gd3"] = {"images_confirmed": len(confirmed), "images_auto_accepted": len(green_ok),
                          "ai_objects_wrong_fixed": fixed_wrong,
                          "gate_d_green_sample_error_pct": round(100 * gs_wrong / max(1, gs_obj), 1),
                          "green_leak_error_pct": round(100 * ga_wrong / max(1, ga_obj), 1),
                          "note": f"Mô phỏng: người sửa = nhãn GT {'IDD' if on_idd else 'BDD100K'}; không có thời gian/click"}
            rec["gd3"]["gate_d_alert"] = alert
            rec["gd3"]["gate_d_escalated_all_green"] = alert   # báo động → đã duyệt + sửa toàn bộ Xanh
            # Xuất dataset của batch: ảnh đã xác nhận = nhãn GT; Xanh tự nhận = nhãn AI
            ent = det_entries(confirmed)
            ent += [(it["image"], it["size"][0], it["size"][1], [(o["label"], o["bbox"]) for o in it["objects"]]) for it in green_ok]
            jsave(out_dir / f"labels_round{R}_coco.json", boxes_coco(ent))
            save(k("gd3"))
        cand = f"{tag}v{R + 1}"
        if step(k("learn")) and step(k("learn_yolo")):  # GĐ4a – Học lại YOLO-World rồi sao lưu ngay (trước SAM2)
            base = S["active"] if R >= WARM_FROM else "v0"
            S["learn_base"] = base
            learn_yolo(cand, det_entries(S["confirmed"]), base=base)
            S["pending"] = cand
            save(k("learn_yolo"))
        if step(k("learn")):  # GĐ4b – Học lại decoder SAM2 (chỉ nhãn đã xác nhận) rồi hoàn tất mốc learn
            base = S.get("learn_base") or (S["active"] if R >= WARM_FROM else "v0")
            S["learn_base"] = base
            learn_sam(cand, subset_coco(gt_pool, S["confirmed"]), base=base)
            S["pending"] = cand
            save(k("learn"))
        if step(k("eval")):  # v(K+1) chỉ dùng khi tốt hơn trên test vàng
            evaluate(cand)
            prev = S["active"]
            eval_hard(prev)    # model cũ chưa chấm test lớp khó (bản sao lưu trước 07/12) → chấm bù
            eval_hard("v0")
            eval_idd(prev)
            eval_idd("v0")
            hard_pair = (S["hard_items"][cand], S["hard_items"][prev], gt_hard) if hard_names else None
            idd_pair = (S["idd_items"][cand], S["idd_items"][prev], gt_idd_test) if (has_idd and R >= a.idd_from) else None
            ok, why, boot = accept_boot(S["test_items"][cand], S["test_items"][prev], gt_test,
                                        S["cards"][cand], S["cards"][prev], S["base"], hard_pair, idd_pair,
                                        idd_only=on_idd)
            rec["learn"] = {"candidate": cand, "base": S.get("learn_base", "v0"),
                            "confirmed_images_total": len(S["confirmed"]), "card": S["cards"][cand],
                            "prev_model": prev, "prev_card": S["cards"][prev], "accepted": ok, "reason": why,
                            "delta_ci90": boot}
            print(f"  {cand} vs {prev} → {'NHẬN' if ok else 'KHÔNG NHẬN'} ({why})", flush=True)
            if ok:
                S["active"] = cand
            S["pending"] = None
            save(k("eval"))
        if step(k("qc")):  # Học lại QC: seed + kho phản hồi (ngưỡng giữ nguyên từ seed)
            S["qc"] = f"{tag}qc-{R + 1}"
            fx = [x for x in S["fb_X"] if len(x)]
            fy = [v_ for v_ in S["fb_y"] if len(v_)]
            st = train_qc(np.r_[(S["seed_X"], *fx)], np.r_[(S["seed_y"], *fy)], S["qc"])
            rec["qc"] = {"qc_model": S["qc"], "objects": st["objects"], "feedback_objects": int(sum(map(len, fy))),
                         "auc_cv": st["auc_cv"], "wrong_rate": st["wrong_rate"]}
            save(k("qc"))
        if step(k("report")):  # Báo cáo vòng: model + QC đang dùng trên test vàng (chỉ chấm)
            ti = S["test_items"][S["active"]]
            rec["test_risk"] = risk_report(ti, gate_c(ti, S["qc"], S["thr"]), gt_test)
            if has_idd:  # Cổng C có còn đúng trên đường đông xe máy? (Đỏ phải có mIoU thấp thật)
                eval_idd(S["active"])
                tj = S["idd_items"][S["active"]]
                rec["test_risk_idd"] = risk_report(tj, gate_c(tj, S["qc"], S["thr"]), gt_idd_test)
            rec["model_out"], rec["qc_out"], rec["finished"] = S["active"], S["qc"], now()
            rec["minutes"] = round((time.time() - t0) / 60, 1)
            S["history"].append(rec)
            jsave(out_dir / f"round_{R}.json", rec)
            print(json.dumps({x: rec[x] for x in ("gd2", "gd3", "qc", "test_risk", "test_risk_idd") if x in rec},
                             ensure_ascii=False), flush=True)
            S["cur"] = {}
            write_summary(out_dir, S)
            snapshot_round(out_dir, R, tag, ck, fresh=True)
            save(k("report"))

    write_summary(out_dir, S)
    print("\nXONG →", out_dir, flush=True)


def write_summary(out_dir: Path, S: dict) -> None:
    rows = []
    for h in S["history"]:
        lr = h.get("learn") or {}
        c = lr.get("card") or h.get("v1_card") or h.get("card")
        rows.append({"round": h["round"], "model": h.get("model_out", h.get("model")), "qc": h.get("qc_out", h.get("qc_model")),
                     "candidate": lr.get("candidate", "v1" if h["round"] == 0 else None),
                     "candidate_miou": c["miou"], "candidate_hard_miou": c["hard_miou"],
                     "candidate_sam_oracle": c["sam_oracle_miou"],
                     "candidate_hardset_hard_miou": (c.get("hard_set") or {}).get("hard_miou"),
                     "candidate_idd_miou": (c.get("idd_set") or {}).get("miou"),
                     "candidate_idd_hard_miou": (c.get("idd_set") or {}).get("hard_miou"),
                     "test_risk_idd": h.get("test_risk_idd"),
                     "accepted": lr.get("accepted", h.get("v1_accepted")),
                     "test_risk": h.get("test_risk"), "batch": h.get("gd2"), "gd3": h.get("gd3")})
    jsave(out_dir / "summary.json", {"generated_at": now(), "process": "sơ đồ chốt 07/12 (fine-tune 3 điểm)",
                                     "rounds_done": len(S["history"]) - 1, "active_model": S.get("active"),
                                     "active_qc": S.get("qc"), "thresholds_from_seed": S.get("thr"),
                                     "v0_card": S["cards"].get("v0"), "table": rows})


def save_ckpt(ck: Path, S: dict, tag: str) -> None:
    """Sao lưu sau mỗi giai đoạn: chép model CẦN để chạy tiếp (model đang dùng, ứng viên chưa chấm, QC hiện tại)
    TRƯỚC, rồi mới ghi state.pkl (file tạm → đổi tên) → bản sao lưu luôn nhất quán, nhỏ gọn để đẩy lên Kaggle."""
    import pickle

    md = ck / "models"
    md.mkdir(parents=True, exist_ok=True)
    keep: set[str] = set()
    for ver in {S.get("active"), S.get("pending")} - {None, "v0"}:
        keep |= {f"{ver}.pt", f"sam_{ver}__sam2.1_t.pt"}
    if S.get("qc"):
        keep.add(f"{S['qc']}.joblib")
    srcs = list(FINETUNED_DIR.glob(f"{tag}v*.pt")) + list(QC_MODELS_DIR.glob(f"{tag}qc-*.joblib"))
    srcs += list(FINETUNED_DIR.glob(f"sam_{tag}v*/*.pt"))
    for f in srcs:
        name = f"{f.parent.name}__{f.name}" if f.parent.name.startswith("sam_") else f.name
        dst = md / name
        if name in keep and (not dst.exists() or dst.stat().st_size != f.stat().st_size):
            tmp = md / (name + ".tmp")
            shutil.copy(f, tmp)
            tmp.replace(dst)
    for f in md.glob("*"):
        if f.name not in keep:
            f.unlink()
    tmp = ck / "state.pkl.tmp"
    tmp.write_bytes(pickle.dumps(S))
    tmp.replace(ck / "state.pkl")


def snapshot_round(out_dir: Path, R: int, tag: str, ck: Path, fresh: bool = False) -> None:
    """Lưu riêng kết quả vòng R vào <out>/Vong<R>/ (giữ lại mãi, ckpt/ chỉ giữ model đang dùng):
    model học lại ở vòng này (v<R+1>, sam_v<R+1>, qc-<R+1> – kể cả khi không được nhận) + round_R.json, summary.json,
    labels_round<R>_coco.json (vòng 1 thêm round_0.json). Chỉ chép file còn thiếu, giữ nguyên tên."""
    from m26pipeline.training.sam_finetune import sam_path

    dst = out_dir / f"{tag}Vong{R}"
    dst.mkdir(parents=True, exist_ok=True)
    ver, qc = f"{tag}v{R + 1}", f"{tag}qc-{R + 1}"
    sam_name = sam_path(ver).name
    want = {  # tên trong VongR → các nơi có thể tìm (máy Colab trước, rồi bản sao lưu)
        f"{ver}.pt": [FINETUNED_DIR / f"{ver}.pt", ck / "models" / f"{ver}.pt"],
        f"sam_{ver}__{sam_name}": [sam_path(ver), ck / "models" / f"sam_{ver}__{sam_name}"],
        f"{qc}.joblib": [QC_MODELS_DIR / f"{qc}.joblib", ck / "models" / f"{qc}.joblib"],
    }
    for js in [f"round_{R}.json", "summary.json", f"labels_round{R}_coco.json"] + (["round_0.json"] if R == 1 else []):
        want[js] = [out_dir / js]
    done, miss = [], []
    for name, srcs in want.items():
        src = next((s for s in srcs if s.is_file()), None)
        if (fresh and name == "summary.json") or not (dst / name).exists():  # summary: bản lúc vòng R vừa xong
            if src:
                shutil.copy(src, dst / name)
                done.append(name)
            elif not (dst / name).exists():
                miss.append(name)
    print(f"  [lưu vòng] {dst.name}: chép {len(done)} file" + (f" · thiếu {miss}" if miss else ""), flush=True)


def load_ckpt(ck: Path) -> dict | None:
    """Khôi phục trạng thái + chép model về models/finetuned (YOLO, sam_vK/) và models/qc."""
    import pickle

    if not (ck / "state.pkl").is_file():
        print(f"[KHÔI PHỤC] không có {ck / 'state.pkl'} → chạy từ đầu")
        return None
    FINETUNED_DIR.mkdir(parents=True, exist_ok=True)
    QC_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for f in (ck / "models").glob("*"):
        if "__" in f.name:
            d, n = f.name.split("__", 1)
            (FINETUNED_DIR / d).mkdir(parents=True, exist_ok=True)
            shutil.copy(f, FINETUNED_DIR / d / n)
        else:
            shutil.copy(f, (FINETUNED_DIR if f.suffix == ".pt" else QC_MODELS_DIR) / f.name)
    return pickle.loads((ck / "state.pkl").read_bytes())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prepare").set_defaults(fn=cmd_prepare)
    sub.add_parser("extend").set_defaults(fn=cmd_extend)
    i = sub.add_parser("idd")
    i.add_argument("--src", required=True, help="thư mục đã giải nén IDD Segmentation (có gtFine/, leftImg8bit/)")
    i.add_argument("--n-train", type=int, default=IDD_TRAIN_N)
    i.add_argument("--n-test", type=int, default=IDD_TEST_N)
    i.add_argument("--force", action="store_true")
    i.set_defaults(fn=cmd_idd)
    r = sub.add_parser("run")
    r.add_argument("--rounds", type=int, default=4)
    r.add_argument("--epochs", type=int, default=30, help="epoch YOLO-World")
    r.add_argument("--sam-epochs", type=int, default=2, help="epoch decoder SAM2")
    r.add_argument("--warm-epochs", type=int, default=15, help=f"epoch YOLO-World khi học tiếp (vòng ≥ {WARM_FROM})")
    r.add_argument("--imgsz", type=int, default=640)
    r.add_argument("--batch", type=int, default=16)
    r.add_argument("--out", default="")
    r.add_argument("--runs", default="", help="thư mục tạm cho dữ liệu YOLO + log train")
    r.add_argument("--ckpt", default="", help="thư mục sao lưu (mặc định <out>/ckpt)")
    r.add_argument("--resume", action="store_true", help="chạy tiếp từ bản sao lưu")
    r.add_argument("--idd-from", type=int, default=8, help="từ vòng này lấy batch từ pool IDD (nếu đã chạy lệnh idd)")
    r.add_argument("--idd-to", type=int, default=0, help="vòng IDD cuối cùng (0 = không giới hạn; đặt 9 để vòng 10 quay lại pool BDD)")
    r.add_argument("--idd-batch", type=int, default=IDD_TRAIN_N, help="số ảnh IDD mỗi vòng IDD")
    r.add_argument("--bdd-batch", type=int, default=BATCH, help=f"số ảnh BDD mỗi vòng BDD (mặc định {BATCH})")
    r.add_argument("--smoke", action="store_true", help="dữ liệu tí hon, 1 epoch – chỉ để thử code trên CPU")
    r.set_defaults(fn=cmd_run)
    a = ap.parse_args()
    if a.cmd == "run" and a.smoke:
        a.epochs, a.sam_epochs, a.imgsz, a.batch, a.warm_epochs = 1, 1, 320, 4, 1
    a.fn(a)


if __name__ == "__main__":
    main()
