"""Phần 1 – việc 1.3: chia dữ liệu cố định: thí nghiệm / test vàng / train (seed cố định).

- experiment: ảnh cho thí nghiệm Baseline vs Pilot (người gán nhãn làm trên CVAT).
- gold_calib : nửa đầu test vàng – train/chốt ngưỡng model chấm nhãn (Cổng C), oracle box.
- gold_report: nửa sau test vàng – CHỈ để đánh giá (v0 vs v1, đường công sức). Cấm dùng để train.
- train     : ảnh để fine-tune.

Cùng đầu vào + cùng seed → luôn ra cùng kết quả (danh sách được sắp xếp trước khi xáo trộn).
Bốn tập không bao giờ trùng ảnh.
"""
from __future__ import annotations

import random
from pathlib import Path

SPLIT_NAMES = ("experiment", "gold_calib", "gold_report", "train")
GOLD_SPLITS = ("gold_calib", "gold_report")


def make_splits(
    image_names: list[str],
    out_dir: str,
    n_experiment: int = 50,
    n_gold: int = 200,
    seed: int = 42,
    *,
    train_names: list[str] | None = None,
    n_train: int | None = None,
) -> dict[str, list[str]]:
    """Chia ảnh và ghi `experiment.txt`, `gold_calib.txt`, `gold_report.txt`, `train.txt` vào out_dir.

    n_gold: tổng số ảnh test vàng; chia đôi (gold_calib nhận nửa đầu, làm tròn xuống).

    image_names: nguồn cho experiment và gold (BDD100K val).
    train_names: nguồn cho train (BDD100K train). Không truyền → train = phần còn lại của image_names.
    n_train    : số ảnh train lấy ngẫu nhiên. Không truyền → lấy hết.
    """
    pool = sorted(set(image_names))
    need = n_experiment + n_gold
    if len(pool) < need:
        raise ValueError(f"Cần ít nhất {need} ảnh cho experiment + gold, chỉ có {len(pool)}")
    rng = random.Random(seed)
    rng.shuffle(pool)
    experiment = sorted(pool[:n_experiment])
    gold = pool[n_experiment:need]
    gold_calib = sorted(gold[: n_gold // 2])
    gold_report = sorted(gold[n_gold // 2 :])

    if train_names is None:
        train_pool = pool[need:]
    else:
        used = set(experiment) | set(gold)
        train_pool = sorted(set(train_names) - used)
        rng.shuffle(train_pool)
    if n_train is not None:
        if len(train_pool) < n_train:
            raise ValueError(f"Cần {n_train} ảnh train, chỉ có {len(train_pool)}")
        train_pool = train_pool[:n_train]
    train = sorted(train_pool)

    splits = {"experiment": experiment, "gold_calib": gold_calib, "gold_report": gold_report, "train": train}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, names in splits.items():
        (out / f"{name}.txt").write_text("".join(n + "\n" for n in names), encoding="utf-8")
    return splits


def read_split(out_dir: str, name: str) -> list[str]:
    """Đọc lại một tập đã chia."""
    path = Path(out_dir) / f"{name}.txt"
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
