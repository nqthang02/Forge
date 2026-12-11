"""Fine-tune DECODER của SAM2 (sơ đồ chốt 07/12: "Fine-tune v1 – YOLO-World + SAM2 decoder", "Học lại sau batch").

Encoder ảnh và prompt encoder giữ nguyên (đóng băng); chỉ train `sam_mask_decoder` trên cặp (box GT làm nhiễu ±5–10%,
mask GT). Loss = BCE + Dice trên mask 256×256 + MSE cho đầu dự đoán IoU (để sam_score – đặc trưng của Cổng C – vẫn đúng).

Kết quả lưu thành models/finetuned/sam_<version>/sam2.1_t.pt (giữ đúng tên file để ultralytics nhận kiến trúc);
segment(..., sam_version=<version>) sẽ dùng bản này.
"""
from __future__ import annotations

import random
from pathlib import Path

import numpy as np

from m26pipeline.config import FINETUNED_DIR, PRETRAINED_DIR, load_config
from m26pipeline.metrics.miou import is_crowd
from m26pipeline.utils.rle import counts_to_string, rle_string_to_mask

IMGSZ = 1024
LOW = 256
SAM_CANDIDATES = ("sam2.1_b.pt", "sam2.1_s.pt", "sam2.1_t.pt")


def sam_path(version: str, model_name: str | None = None) -> Path:
    """Đường dẫn file SAM2 cho `version`.

    Hỗ trợ chạy song song nhiều biến thể (vd v12 dùng sam2.1_t.pt, v13 dùng sam2.1_s.pt):
    nếu không truyền `model_name`, ưu tiên tên trong default.yaml rồi tự dò file `sam2.1_*.pt` trong `sam_<version>/`.
    """
    cfg_name = model_name or load_config()["segment"]["model"]
    if version == "v0":
        return PRETRAINED_DIR / cfg_name
    folder = FINETUNED_DIR / f"sam_{version}"
    exact = folder / cfg_name
    if model_name or exact.is_file():
        return exact
    for cand in SAM_CANDIDATES:
        p = folder / cand
        if p.is_file():
            return p
    return exact


def jitter_box(b: list[float], w: int, h: int, rng: random.Random, lo: float = 0.05, hi: float = 0.10) -> list[float]:
    """[x,y,w,h] → xyxy, mỗi cạnh dịch ±(5–10%) kích thước box (dấu ngẫu nhiên), kẹp trong ảnh."""
    x, y, bw, bh = b
    d = lambda s: rng.choice((-1, 1)) * rng.uniform(lo, hi) * s  # noqa: E731
    x1, y1, x2, y2 = x + d(bw), y + d(bh), x + bw + d(bw), y + bh + d(bh)
    x1, x2 = sorted((min(max(x1, 0), w - 1), min(max(x2, 0), w - 1)))
    y1, y2 = sorted((min(max(y1, 0), h - 1), min(max(y2, 0), h - 1)))
    return [x1, y1, max(x2, x1 + 1), max(y2, y1 + 1)]


def _target(mask: np.ndarray) -> np.ndarray:
    """Mask gốc (h,w) → khung 256×256 của decoder (letterbox 1024 không căn giữa, đệm phải/dưới)."""
    import cv2

    h, w = mask.shape
    r = IMGSZ / max(h, w)
    nh, nw = round(h * r), round(w * r)
    m = cv2.resize(mask.astype(np.float32), (nw, nh), interpolation=cv2.INTER_LINEAR)
    canvas = np.zeros((IMGSZ, IMGSZ), np.float32)
    canvas[:nh, :nw] = m
    return cv2.resize(canvas, (LOW, LOW), interpolation=cv2.INTER_AREA)


def samples_from_coco(coco: dict, images_dir: str, min_area: int = 100) -> list[tuple[str, int, int, list]]:
    """COCO mask GT → [(đường dẫn ảnh, h, w, [(bbox, rle counts str)])], bỏ crowd và vật quá nhỏ."""
    by_img: dict[int, list] = {}
    for a in coco["annotations"]:
        seg = a.get("segmentation")
        if is_crowd(a) or not isinstance(seg, dict) or a.get("area", 0) < min_area:
            continue
        raw_cnt = seg.get("counts")
        cnt = counts_to_string(raw_cnt) if isinstance(raw_cnt, list) else raw_cnt
        if not isinstance(cnt, str):
            continue
        by_img.setdefault(a["image_id"], []).append((a["bbox"], cnt))
    out = []
    for im in coco["images"]:
        if im["id"] in by_img:
            out.append((str(Path(images_dir) / im["file_name"]), int(im["height"]), int(im["width"]), by_img[im["id"]]))
    return out


def finetune_sam(samples: list[tuple[str, int, int, list]], out_version: str, base_version: str = "v0",
                 epochs: int = 2, lr: float = 1e-5, max_obj: int = 16, seed: int = 42, log_every: int = 200,
                 ckpt_dir: str | None = None) -> str:
    """Train decoder SAM2 trên `samples` (xem samples_from_coco) → lưu sam_<out_version>. Trả đường dẫn file.

    base_version: "v0", "v11"… hoặc tên/đường dẫn file pretrained .pt (vd "sam2.1_s.pt", "sam2.1_b.pt").
    ckpt_dir: nếu truyền (vd thư mục trên Drive), tự động lưu checkpoint sau MỖI epoch và khôi phục tiếp khi chạy lại.
    """
    import torch
    import torch.nn.functional as F
    from ultralytics import SAM

    dev = load_config()["runtime"]["device"]
    rng = random.Random(seed)
    torch.manual_seed(seed)
    if base_version.endswith(".pt"):
        base_p = Path(base_version)
        src = str(base_p) if base_p.is_file() else (
            str(PRETRAINED_DIR / base_p.name) if (PRETRAINED_DIR / base_p.name).is_file() else base_version
        )
        out_model_name = base_p.name
    else:
        bp = sam_path(base_version)
        src = str(bp)
        out_model_name = bp.name
    sam = SAM(src)
    first = samples[0]
    sam.predict(first[0], bboxes=[[0, 0, 10, 10]], device=dev, verbose=False)  # khởi tạo predictor
    p = sam.predictor
    model = p.model
    for prm in model.parameters():
        prm.requires_grad_(False)
    dec = model.sam_mask_decoder
    for prm in dec.parameters():
        prm.requires_grad_(True)
    opt = torch.optim.AdamW([q for q in dec.parameters() if q.requires_grad], lr=lr, weight_decay=1e-4)

    ep_ckpt = (Path(ckpt_dir) / f"sam_{out_version}_ep.pt") if ckpt_dir else None
    start_ep, step, run = 0, 0, []
    if ep_ckpt and ep_ckpt.is_file():
        ck = torch.load(ep_ckpt, map_location=dev, weights_only=False)
        dec.load_state_dict(ck["dec"])
        opt.load_state_dict(ck["opt"])
        start_ep = int(ck.get("ep", 0))
        step = int(ck.get("step", 0))
        if "rng" in ck:
            rng.setstate(ck["rng"])
        print(f"    [khôi phục SAM2] tiếp từ epoch {start_ep + 1}/{epochs} (đã qua {step} bước)", flush=True)

    for ep in range(start_ep, epochs):
        order = list(range(len(samples)))
        rng.shuffle(order)
        for i in order:
            path, h, w, objs = samples[i]
            objs = rng.sample(objs, min(max_obj, len(objs)))
            with torch.no_grad():
                p.set_image(path)
            feats = p.features
            boxes = [jitter_box(b, w, h, rng) for b, _ in objs]
            pts, lbl, _ = p._prepare_prompts((IMGSZ, IMGSZ), (h, w), bboxes=np.array(boxes, np.float32))
            tgt = torch.as_tensor(np.stack([_target(rle_string_to_mask([h, w], c)) for _, c in objs]),
                                  device=pts.device).unsqueeze(1)
            dec.train()
            sparse, dense = model.sam_prompt_encoder(points=(pts, lbl), boxes=None, masks=None)
            hr = [f[-1].unsqueeze(0) for f in feats["high_res_feats"]]
            low, iou_pred, _, _ = dec(image_embeddings=feats["image_embed"][[-1]],
                                      image_pe=model.sam_prompt_encoder.get_dense_pe(),
                                      sparse_prompt_embeddings=sparse, dense_prompt_embeddings=dense,
                                      multimask_output=False, repeat_image=len(objs) > 1, high_res_features=hr)
            low = low[:, :1].float()
            prob = low.sigmoid()
            t = (tgt > 0.5).float()
            bce = F.binary_cross_entropy_with_logits(low, tgt)
            inter = (prob * t).sum((1, 2, 3))
            dice = 1 - (2 * inter + 1) / (prob.sum((1, 2, 3)) + t.sum((1, 2, 3)) + 1)
            with torch.no_grad():
                hard = (prob > 0.5).float()
                u = ((hard + t) > 0).float().sum((1, 2, 3))
                true_iou = (hard * t).sum((1, 2, 3)) / u.clamp(min=1)
            loss = bce + dice.mean() + F.mse_loss(iou_pred[:, 0].float(), true_iou)
            opt.zero_grad()
            loss.backward()
            opt.step()
            run.append(loss.item())
            step += 1
            if step % log_every == 0:
                print(f"    SAM2 decoder ep{ep + 1} bước {step}: loss {np.mean(run[-log_every:]):.4f}", flush=True)
            p.reset_image()
        if ep_ckpt:
            ep_ckpt.parent.mkdir(parents=True, exist_ok=True)
            tmp = ep_ckpt.with_name(ep_ckpt.name + ".tmp")
            torch.save({"ep": ep + 1, "dec": dec.state_dict(), "opt": opt.state_dict(),
                        "step": step, "rng": rng.getstate()}, tmp)
            tmp.replace(ep_ckpt)
            print(f"    [sao lưu SAM2 epoch {ep + 1}/{epochs}] → {ep_ckpt}", flush=True)
    dec.eval()
    out = sam_path(out_version, model_name=out_model_name)
    out.parent.mkdir(parents=True, exist_ok=True)
    # lưu fp16 (như file gốc, ~78 MB); load_state_dict tự đổi về kiểu của model
    torch.save({"model": {k: (v.detach().cpu().half() if v.is_floating_point() else v.detach().cpu())
                          for k, v in model.state_dict().items()}}, out)
    tail = f"{np.mean(run[-50:]):.4f}" if run else "khôi phục đủ epoch"
    print(f"    SAM2 decoder → {out} (loss cuối {tail}, {step} bước)", flush=True)
    return str(out)
