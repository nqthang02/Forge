# M26 – IDD ĐỢT 2 CHO VÒNG 9 TRÊN COLAB (chỉ tải + lọc + chuyển nhãn, KHÔNG train)
# Dán NGUYÊN ô này vào Colab → chạy. Runtime CPU là đủ. Cần secret KAGGLE_API_TOKEN + file đợt 1 trên Drive
# (MyDrive/m26_rounds/idd/m26-idd.zip – đã có từ vòng 8).
#
# 1. Tải lại IDD Segmentation (sounakp/idd-segmentation, ≈18 GB) – chỉ giải nén split train.
# 2. Chọn 2.000 ảnh MỚI từ split train IDD, KHÔNG trùng 3.000 ảnh đợt 1 (đọc idd_pool.txt trong m26-idd.zip):
#      - chỉ khung có ≥ 3 vật thuộc 8 lớp;
#      - 60% ca khó = ≥ 3 xe hai bánh/người lái (motorcycle + rider + bicycle);
#      - 40% còn lại ưu tiên khung nhiều ô tô (≥ 3 car) – vòng 8 car trên BDD hơi giảm.
#    Test IDD 300 ảnh GIỮ NGUYÊN (từ split val, đợt 1) để so được với vòng 8.
# 3. Lọc về 8 lớp như đợt 1 (person→pedestrian; lớp khác bỏ; "…group" = crowd; mask theo thứ tự che khuất; rộng 1280).
# 4. Lưu MyDrive/m26_rounds/idd/m26-idd-2.zip (data/splits/idd_pool2.txt, data/processed/gt_coco_idd_pool2.json, ảnh).
# Chạy lại khi đã có file trên Drive → bỏ qua (xóa file đó nếu muốn làm lại).
import glob, json, os, random, shutil, subprocess, sys, time, zipfile
from collections import Counter

PART, NEW_N, HARD_SHARE, MIN_OBJ, MIN_TWO_WHEEL, MIN_CAR = 2, 2000, 0.6, 3, 3, 3
OUT = '/content/drive/MyDrive/m26_rounds/idd'
RAW, WORK = '/content/idd_raw', '/content/idd_m26_2'
ZIP1, ZIP = f'{OUT}/m26-idd.zip', f'{OUT}/m26-idd-{PART}.zip'
MAP = {'person': 'pedestrian', 'rider': 'rider', 'car': 'car', 'truck': 'truck', 'bus': 'bus', 'train': 'train',
       'motorcycle': 'motorcycle', 'bicycle': 'bicycle'}
CLASSES = ['pedestrian', 'rider', 'car', 'truck', 'bus', 'train', 'motorcycle', 'bicycle']   # thứ tự = category_id − 1
TWO_WHEEL = {'motorcycle', 'rider', 'bicycle'}

if not os.path.isdir('/content/drive/MyDrive'):
    from google.colab import drive
    drive.mount('/content/drive')
if os.path.isfile(ZIP):
    raise SystemExit(f'Đã có {ZIP} ({os.path.getsize(ZIP) // 2**20} MB) – không làm lại. Xóa file này nếu muốn chuẩn bị lại.')
if not os.path.isfile(ZIP1):
    raise SystemExit(f'Thiếu {ZIP1} (đợt 1) – cần nó để loại 3.000 ảnh đã dùng')
with zipfile.ZipFile(ZIP1) as z:
    old = set(z.read('data/splits/idd_pool.txt').decode().split()) | set(z.read('data/splits/idd_test.txt').decode().split())
print(f'Đợt 1: {len(old)} ảnh (pool + test) → loại khỏi đợt {PART}', flush=True)
if not os.environ.get('KAGGLE_API_TOKEN'):
    from google.colab import userdata
    os.environ['KAGGLE_API_TOKEN'] = userdata.get('KAGGLE_API_TOKEN')   # từ Secrets, không in ra
subprocess.run([sys.executable, '-m', 'pip', '-q', 'install', 'kaggle>=1.8', 'pycocotools'], check=True)
import numpy as np
from PIL import Image, ImageDraw
from pycocotools import mask as mu

# ---------------------------------------------------------------- 1. tải + giải nén (chỉ train)
t0 = time.time()
if not glob.glob(f'{RAW}/**/gtFine/train', recursive=True):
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
    print(f'Đã tải {os.path.getsize(z) // 2**30} GB ({round((time.time() - t0) / 60)} phút) → giải nén train…', flush=True)
    subprocess.run(['unzip', '-q', '-o', z, '*gtFine/train/*', '*leftImg8bit/train/*', '-d', RAW], check=True)
    os.remove(z)
ROOT = os.path.dirname(glob.glob(f'{RAW}/**/gtFine', recursive=True)[0])
print('IDD ở', ROOT, flush=True)


def new_name(seq, frame):
    return f'idd_tr_{seq}_{frame}.jpg'   # giống đợt 1 (m26pipeline.data.idd.new_name)


# ---------------------------------------------------------------- 2. chọn 2.000 ảnh mới
def frames():
    out = []
    for j in sorted(glob.glob(f'{ROOT}/gtFine/train/*/*_gtFine_polygons.json')):
        seq, frame = os.path.basename(os.path.dirname(j)), os.path.basename(j).split('_gtFine')[0]
        if new_name(seq, frame) in old:
            continue
        img = next((p for e in ('png', 'jpg', 'jpeg') for p in [f'{ROOT}/leftImg8bit/train/{seq}/{frame}_leftImg8bit.{e}']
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


fr = frames()
for f in fr:
    f['count'] = count_objects(json.load(open(f['json'], encoding='utf-8')))
ok = [f for f in fr if sum(f['count'].values()) >= MIN_OBJ]
hard = [f for f in ok if sum(f['count'][c] for c in TWO_WHEEL) >= MIN_TWO_WHEEL]
hard_ids = {id(f) for f in hard}
cars = [f for f in ok if id(f) not in hard_ids and f['count']['car'] >= MIN_CAR]
rest = [f for f in ok if id(f) not in hard_ids and f['count']['car'] < MIN_CAR]
rng = random.Random(42 + PART)
for lst in (hard, cars, rest):
    rng.shuffle(lst)
n_hard = min(len(hard), round(NEW_N * HARD_SHARE))
pick = hard[:n_hard]
pick += (cars + rest)[: NEW_N - len(pick)]          # 40%: ưu tiên nhiều ô tô, thiếu thì bù ca thường
pick += hard[n_hard:][: NEW_N - len(pick)]          # vẫn thiếu thì bù ca khó
if len(pick) < NEW_N:
    raise SystemExit(f'IDD train còn {len(ok)} khung đủ điều kiện chưa dùng (cần {NEW_N})')
print(f'IDD train chưa dùng: {len(fr)} khung · {len(ok)} có ≥{MIN_OBJ} vật · {len(hard)} ca khó · {len(cars)} nhiều ô tô '
      f'→ lấy {NEW_N} ({sum(id(f) in hard_ids for f in pick)} ca khó)', flush=True)
pick.sort(key=lambda f: (f['seq'], f['frame']))


# ---------------------------------------------------------------- 3. chuyển sang COCO 8 lớp (giống đợt 1)
def convert(pick, img_dir):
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
        for k, o in enumerate(objs, 1):   # vật sau che vật trước
            draw.polygon([(float(x) * s, float(y) * s) for x, y in o['polygon']], fill=k)
        lab = np.asarray(canvas)
        name = new_name(f['seq'], f['frame'])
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
            print(f'  {i}/{len(pick)} ảnh', flush=True)
    return {'images': images, 'annotations': anns,
            'categories': [{'id': i + 1, 'name': c, 'supercategory': ''} for i, c in enumerate(CLASSES)]}


shutil.rmtree(WORK, ignore_errors=True)
for d in ('data/splits', 'data/processed'):
    os.makedirs(f'{WORK}/{d}', exist_ok=True)
coco = convert(pick, f'{WORK}/data/raw/idd_m26/images')
names = [im['file_name'] for im in coco['images']]
assert len(names) == NEW_N and len(set(names)) == NEW_N and not set(names) & old, 'RÒ/TRÙNG với đợt 1'
open(f'{WORK}/data/splits/idd_pool{PART}.txt', 'w').write('\n'.join(names) + '\n')
json.dump(coco, open(f'{WORK}/data/processed/gt_coco_idd_pool{PART}.json', 'w'))
cnt = Counter(CLASSES[a['category_id'] - 1] for a in coco['annotations'] if not a['iscrowd'])
print(f'  idd_pool{PART}: {len(names)} ảnh · {sum(cnt.values())} vật · ' + ', '.join(f'{c} {cnt[c]}' for c in CLASSES), flush=True)

# ---------------------------------------------------------------- 4. lưu Drive
with zipfile.ZipFile(ZIP + '.tmp', 'w', zipfile.ZIP_STORED) as zo:
    for f in sorted(glob.glob(f'{WORK}/data/**/*', recursive=True)):
        if os.path.isfile(f):
            zo.write(f, os.path.relpath(f, WORK))
os.replace(ZIP + '.tmp', ZIP)
print(f'\nXONG ({round((time.time() - t0) / 60)} phút): {ZIP} · {os.path.getsize(ZIP) // 2**20} MB')
