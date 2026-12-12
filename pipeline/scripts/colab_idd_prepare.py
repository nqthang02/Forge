# M26 – CHUẨN BỊ IDD CHO VÒNG 8 TRÊN COLAB (chỉ tải + lọc + chuyển nhãn, KHÔNG train)
# Dán NGUYÊN ô này vào Colab → chạy. Runtime CPU là đủ (không cần GPU). Cần secret KAGGLE_API_TOKEN (đã có).
#
# 1. Tải IDD Segmentation (bản sao trên Kaggle: sounakp/idd-segmentation, ≈20 GB) vào máy Colab.
# 2. Chọn ảnh SÁT ĐỀ TÀI (đường đông xe máy):
#      - chỉ lấy khung có ≥ 3 vật thuộc 8 lớp;
#      - 60% "ca khó" = khung có ≥ 3 xe hai bánh/người lái (motorcycle + rider + bicycle), 40% ca thường;
#      - 3.000 ảnh từ split train của IDD (pool cho vòng 8) + 300 ảnh từ split val (CHỈ để chấm, không train).
# 3. Lọc về 8 lớp M26: person→pedestrian, rider, car, truck, bus, train, motorcycle, bicycle (rider và xe là 2 object);
#    lớp khác (autorickshaw, vehicle fallback…) bỏ; "…group" = vùng crowd. Mask theo đúng thứ tự che khuất.
#    Ảnh thu về rộng 1280 (như BDD100K).
# 4. Lưu MyDrive/m26_rounds/idd/m26-idd.zip (≈0,5 GB) – notebook colab_1_vong.ipynb đọc file này để chạy vòng 8.
# Chạy lại khi đã có file trên Drive → bỏ qua (xóa file đó nếu muốn làm lại).
import glob, json, os, random, shutil, subprocess, sys, time, zipfile
from collections import Counter

TRAIN_N, TEST_N, HARD_SHARE, MIN_OBJ, MIN_TWO_WHEEL = 3000, 300, 0.6, 3, 3
OUT = '/content/drive/MyDrive/m26_rounds/idd'
RAW, WORK = '/content/idd_raw', '/content/idd_m26'
ZIP = f'{OUT}/m26-idd.zip'
MAP = {'person': 'pedestrian', 'rider': 'rider', 'car': 'car', 'truck': 'truck', 'bus': 'bus', 'train': 'train',
       'motorcycle': 'motorcycle', 'bicycle': 'bicycle'}
CLASSES = ['pedestrian', 'rider', 'car', 'truck', 'bus', 'train', 'motorcycle', 'bicycle']   # thứ tự = category_id − 1
TWO_WHEEL = {'motorcycle', 'rider', 'bicycle'}

if not os.path.isdir('/content/drive/MyDrive'):
    from google.colab import drive
    drive.mount('/content/drive')
if os.path.isfile(ZIP):
    raise SystemExit(f'Đã có {ZIP} ({os.path.getsize(ZIP) // 2**20} MB) – không làm lại. Xóa file này nếu muốn chuẩn bị lại.')
if not os.environ.get('KAGGLE_API_TOKEN'):
    from google.colab import userdata
    os.environ['KAGGLE_API_TOKEN'] = userdata.get('KAGGLE_API_TOKEN')   # từ Secrets, không in ra
subprocess.run([sys.executable, '-m', 'pip', '-q', 'install', 'kaggle>=1.8', 'pycocotools'], check=True)
import numpy as np
from PIL import Image, ImageDraw
from pycocotools import mask as mu

# ---------------------------------------------------------------- 1. tải + giải nén (chỉ nhãn + ảnh train/val)
t0 = time.time()
if not glob.glob(f'{RAW}/**/gtFine/val', recursive=True):
    os.makedirs(RAW, exist_ok=True)
    for lan in range(3):
        r = subprocess.run(['kaggle', 'datasets', 'download', 'sounakp/idd-segmentation', '-p', RAW],
                           capture_output=True, text=True)
        if r.returncode == 0:
            break
        msg = (r.stdout + r.stderr)[-300:]
        print(f'  tải lỗi (lần {lan + 1}): {msg}')
        if '401' in msg or '403' in msg:
            raise SystemExit('Token Kaggle sai/hết hạn → sửa secret KAGGLE_API_TOKEN rồi chạy lại')
        time.sleep(30)
    else:
        raise SystemExit('Không tải được IDD sau 3 lần – chờ vài phút rồi chạy lại')
    z = glob.glob(f'{RAW}/*.zip')[0]
    print(f'Đã tải {os.path.getsize(z) // 2**30} GB ({round((time.time() - t0) / 60)} phút) → giải nén train/val…', flush=True)
    subprocess.run(['unzip', '-q', '-o', z, '*gtFine/train/*', '*gtFine/val/*', '*leftImg8bit/train/*',
                    '*leftImg8bit/val/*', '-d', RAW], check=True)
    os.remove(z)
ROOT = os.path.dirname(glob.glob(f'{RAW}/**/gtFine', recursive=True)[0])
print('IDD ở', ROOT, flush=True)


# ---------------------------------------------------------------- 2. chọn ảnh sát đề tài
def frames(split):
    out = []
    for j in sorted(glob.glob(f'{ROOT}/gtFine/{split}/*/*_gtFine_polygons.json')):
        seq, frame = os.path.basename(os.path.dirname(j)), os.path.basename(j).split('_gtFine')[0]
        img = next((p for e in ('png', 'jpg', 'jpeg') for p in [f'{ROOT}/leftImg8bit/{split}/{seq}/{frame}_leftImg8bit.{e}']
                    if os.path.isfile(p)), None)
        if img:
            out.append({'seq': seq, 'frame': frame, 'json': j, 'image': img})
    return out


def count_objects(poly):
    c = Counter()
    for o in poly.get('objects', []):
        name = str(o.get('label', '')).strip().lower()
        if o.get('deleted') or name not in MAP or len(o.get('polygon') or []) < 3:
            continue
        p = np.asarray(o['polygon'], dtype=float)
        if 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1))) >= 100:
            c[MAP[name]] += 1
    return c


def select(split, n):
    fr = frames(split)
    for f in fr:
        f['count'] = count_objects(json.load(open(f['json'], encoding='utf-8')))
    ok = [f for f in fr if sum(f['count'].values()) >= MIN_OBJ]
    hard = [f for f in ok if sum(f['count'][c] for c in TWO_WHEEL) >= MIN_TWO_WHEEL]
    rest = [f for f in ok if f not in hard]
    rng = random.Random(42)
    rng.shuffle(hard)
    rng.shuffle(rest)
    n_hard = min(len(hard), round(n * HARD_SHARE))
    pick = hard[:n_hard] + rest[:n - n_hard]
    pick += hard[n_hard:][: n - len(pick)]   # thiếu ca thường thì bù ca khó
    if len(pick) < n:
        raise SystemExit(f'IDD {split}: chỉ có {len(ok)} khung đủ điều kiện (cần {n})')
    for f in pick:
        f['hard'] = f in hard
    print(f'IDD {split}: {len(fr)} khung · {len(ok)} có ≥{MIN_OBJ} vật 8 lớp · {len(hard)} ca khó → lấy {n} '
          f'({sum(f["hard"] for f in pick)} ca khó, {sum(not f["hard"] for f in pick)} ca thường)', flush=True)
    return sorted(pick, key=lambda f: (f['seq'], f['frame']))


# ---------------------------------------------------------------- 3. chuyển sang COCO 8 lớp (mask RLE nén)
def convert(pick, split, img_dir):
    os.makedirs(img_dir, exist_ok=True)
    images, anns = [], []
    for i, f in enumerate(pick, 1):
        poly = json.load(open(f['json'], encoding='utf-8'))
        H, W = int(poly['imgHeight']), int(poly['imgWidth'])
        s = 1280 / W if W > 1280 else 1.0
        w, h = round(W * s), round(H * s)
        objs = [o for o in poly.get('objects', []) if not o.get('deleted') and len(o.get('polygon') or []) >= 3]
        canvas = Image.new('I', (w, h), 0)
        draw = ImageDraw.Draw(canvas)
        for k, o in enumerate(objs, 1):   # vẽ theo thứ tự: vật sau che vật trước (kể cả cột, biển…)
            draw.polygon([(float(x) * s, float(y) * s) for x, y in o['polygon']], fill=k)
        lab = np.asarray(canvas)
        name = f"idd_{'tr' if split == 'train' else split}_{f['seq']}_{f['frame']}.jpg"
        with Image.open(f['image']) as im:
            im.convert('RGB').resize((w, h), Image.BILINEAR).save(f'{img_dir}/{name}', quality=92)
        iid = len(images) + 1
        images.append({'id': iid, 'file_name': name, 'height': h, 'width': w})
        for k, o in enumerate(objs, 1):
            lb = str(o['label']).strip().lower()
            crowd = lb.endswith('group')
            cls = MAP.get(lb[:-5] if crowd else lb)
            m = (lab == k) if cls else None
            if cls is None or not m.any():
                continue
            rle = mu.encode(np.asfortranarray(m.astype(np.uint8)))
            anns.append({'id': len(anns) + 1, 'image_id': iid, 'category_id': CLASSES.index(cls) + 1,
                         'segmentation': {'size': [h, w], 'counts': rle['counts'].decode()},
                         'area': int(mu.area(rle)), 'bbox': [float(v) for v in mu.toBbox(rle)], 'iscrowd': int(crowd)})
        if i % 500 == 0:
            print(f'  {split}: {i}/{len(pick)} ảnh', flush=True)
    return {'images': images, 'annotations': anns,
            'categories': [{'id': i + 1, 'name': c, 'supercategory': ''} for i, c in enumerate(CLASSES)]}


shutil.rmtree(WORK, ignore_errors=True)
for d in ('data/splits', 'data/processed'):
    os.makedirs(f'{WORK}/{d}', exist_ok=True)
names = {}
for split, key, n in (('train', 'pool', TRAIN_N), ('val', 'test', TEST_N)):
    coco = convert(select(split, n), split, f'{WORK}/data/raw/idd_m26/images')
    names[key] = [im['file_name'] for im in coco['images']]
    open(f'{WORK}/data/splits/idd_{key}.txt', 'w').write('\n'.join(names[key]) + '\n')
    json.dump(coco, open(f'{WORK}/data/processed/gt_coco_idd_{key}.json', 'w'))
    cnt = Counter(CLASSES[a['category_id'] - 1] for a in coco['annotations'] if not a['iscrowd'])
    print(f'  idd_{key}: {len(names[key])} ảnh · {sum(cnt.values())} vật · ' + ', '.join(f'{c} {cnt[c]}' for c in CLASSES), flush=True)
assert not set(names['pool']) & set(names['test']), 'RÒ DỮ LIỆU: pool trùng test'
assert len(names['pool']) == TRAIN_N and len(names['test']) == TEST_N

# ---------------------------------------------------------------- 4. lưu Drive
os.makedirs(OUT, exist_ok=True)
with zipfile.ZipFile(ZIP + '.tmp', 'w', zipfile.ZIP_STORED) as zo:
    for f in sorted(glob.glob(f'{WORK}/data/**/*', recursive=True)):
        if os.path.isfile(f):
            zo.write(f, os.path.relpath(f, WORK))
os.replace(ZIP + '.tmp', ZIP)
print(f'\nXONG ({round((time.time() - t0) / 60)} phút): {ZIP} · {os.path.getsize(ZIP) // 2**20} MB')
# Muốn tải về máy: from google.colab import files; files.download(ZIP)   (hoặc tải từ Google Drive)
