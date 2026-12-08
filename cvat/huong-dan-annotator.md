# Hướng dẫn làm thí nghiệm Baseline vs Pilot (SRS 4.1)

Dành cho **2 thành viên** làm thí nghiệm (gọi là **người A** và **người B**). Mỗi người tự làm trọn batch của mình
trên tài khoản web M26 và tài khoản CVAT riêng, không ai giao việc cho ai.

Mục đích: đo xem sửa mask AI gợi ý (**Pilot**) nhanh hơn vẽ tay (**Baseline**) bao nhiêu, với chất lượng không kém.
Thời gian và số click được **đo tự động từ log CVAT**, nên cách làm việc ảnh hưởng trực tiếp tới số liệu.

---

## 1. Chuẩn bị (làm 1 lần, trước ngày thí nghiệm)

1. **Tài khoản CVAT:** đăng nhập `https://cvat.edufun.ai` bằng tài khoản leader cấp.
2. **Tạo token CVAT:** CVAT → góc phải trên → *Profile* → *Access tokens* → tạo token mới, chép lại.
   Token là mật khẩu: không gửi qua chat, không dán vào tài liệu.
3. **Tài khoản web M26:** mở trang web demo → *Đăng ký* (email + mật khẩu ≥ 8 ký tự).
4. **Nối CVAT:** web → trang *Kết nối CVAT* → chọn `cvat.edufun.ai` → dán token → *Lưu*. Trạng thái phải là
   "Đã kết nối" kèm tên tài khoản CVAT của bạn. Web không hiện lại token – đúng như vậy.
5. **Luyện tay:** làm thử **3 ảnh** ngoài tập thí nghiệm (leader gửi) cho quen công cụ polygon, brush, SAM2.
   Không tính vào số liệu.

---

## 2. Tạo batch thí nghiệm (mỗi người tạo 1 batch của mình)

Trên web → *Batch* → *Tạo batch*:

| | Người A | Người B |
|---|---|---|
| Tên batch | `exp_A` | `exp_B` |
| Nguồn ảnh | split **`experiment`** (50 ảnh) | split **`experiment`** (50 ảnh) |
| "Batch thí nghiệm (có Baseline)" | **bật** | **bật** |
| Nửa vẽ tay (Baseline) | **H1** | **H2** |

Sau đó: *Chạy AI* → chờ xong (vài chục phút) → xem tab Đỏ/Vàng/Xanh → *Đẩy lên CVAT*.

Hai nửa H1/H2 đã được chia sẵn (25/25 ảnh, số vật thể bằng nhau). Mỗi người vẽ tay một nửa và sửa AI nửa còn lại,
ngược nhau, nên cả 50 ảnh đều có cả hai cách làm mà **không ai làm một ảnh hai lần**.

Trong CVAT của bạn sẽ có các task:

| Task | Ảnh | Bạn làm gì |
|---|---|---|
| `<batch>_baseline` | 25 ảnh nửa vẽ tay của bạn | **Vẽ tay**, không dùng AI |
| `<batch>_pilot_red` | Ảnh **Đỏ** của nửa còn lại, rủi ro nhất trước | **Sửa kỹ** mask AI |
| `<batch>_pilot_yellow` | Ảnh **Vàng** | **Xem nhanh**, sửa chỗ sai |
| `<batch>_pilot_green` | Ảnh **Xanh** | Chỉ xem **ảnh mẫu duyệt** (mục 5) |

Màu nào không có ảnh thì không có task màu đó.

---

## 3. Thứ tự làm (để so sánh công bằng)

| Người | Làm trước | Làm sau |
|---|---|---|
| **A** | `exp_A_baseline` (vẽ tay H1) | các task Pilot (H2) |
| **B** | các task Pilot (H1) | `exp_B_baseline` (vẽ tay H2) |

Một người vẽ tay trước, người kia sửa AI trước, để hiệu ứng "quen tay" chia đều cho hai cách. Trong phần Pilot,
làm theo thứ tự **Đỏ → Vàng → Xanh (mẫu duyệt)**.

---

## 4. Quy định khi gán nhãn (cả Baseline và Pilot)

- 8 lớp: `pedestrian` (người đi bộ), `rider` (người đang lái/ngồi trên xe đạp, xe máy), `car`, `truck`, `bus`,
  `train`, `motorcycle`, `bicycle`. Người ngồi trên xe máy là `rider`, chiếc xe là `motorcycle` – hai object riêng.
- Mỗi vật thể một **mask** ôm sát mép vật. Bỏ qua vật nhỏ hơn khoảng 10×10 pixel hoặc bị che quá 80%.
- **Làm liên tục**, không bỏ dở giữa ảnh. Khoảng nghỉ > 60 giây không được tính là thời gian làm, nhưng nghỉ
  giữa chừng làm số liệu nhiễu. Muốn nghỉ thì nghỉ **sau khi Save xong một ảnh**.
- Xong mỗi ảnh: **Save** (Ctrl+S) rồi mới sang ảnh tiếp.
- Không mở hai tab CVAT cùng lúc, không làm trên hai máy.
- Gặp chuyện bất thường (CVAT lag, mất mạng, lỡ dùng nhầm công cụ…): ghi lại giờ và việc xảy ra, báo leader.
  Leader ghi vào `experiments/results/notes_<batch>.md`.

### Task Baseline (vẽ tay)
- Dùng **polygon** hoặc **brush**.
- **Tuyệt đối không dùng công cụ AI** (SAM2, interactor, auto-annotation). Log CVAT ghi lại; job có dùng AI bị loại
  khỏi số liệu.

### Task Pilot (sửa mask AI)
- Mask gợi ý đã có sẵn. Chỉ làm 3 việc:
  1. **Sửa** mask sai (lệch mép, dính hai vật, sai lớp).
  2. **Xóa** mask thừa (không phải vật thể, trùng lặp).
  3. **Vẽ thêm** vật thể AI bỏ sót.
- Mask đã đúng thì **để nguyên**, không chỉnh cho "đẹp hơn" – sửa thừa làm tăng thời gian Pilot một cách không cần thiết.
- **Được dùng SAM2** của CVAT để sửa nhanh (nếu leader đã bật trên CVAT).

---

## 5. Tự duyệt (Cổng D) – làm sau khi xong Pilot

Bạn là người tự duyệt nhãn của mình, không có người duyệt riêng.

1. Mỗi job Pilot làm xong: chuyển job sang stage **validation**.
2. Mở trang **Phân loại** trên web để biết ảnh nào phải xem:
   - Tab **Đỏ**: **mọi ảnh**.
   - Tab **Vàng** và tab **Xanh**: bật công tắc **"chỉ mẫu duyệt"**, xem các ảnh hiện ra.
3. Xem lại từng ảnh trong danh sách đó trên CVAT. Ảnh **đạt** khi mọi vật thể khớp mép (gần như trùng khít; vật nhỏ
   hoặc bị che cho phép lệch hơn) và không thiếu vật thể rõ ràng. Ảnh chưa đạt thì sửa ngay.
4. Ảnh Xanh **không** thuộc mẫu duyệt: không mở, không sửa – hệ thống tự nhận.
   **Ngoại lệ:** nếu web báo **"Mẫu Xanh lỗi quá 5% – duyệt toàn bộ ảnh Xanh"** thì xem và sửa **tất cả** ảnh Xanh.
5. Xong hết: chuyển job sang **acceptance / completed**.

Thời gian tự duyệt được tính vào Pilot (công bằng: Baseline không cần duyệt AI).

---

## 6. Kết thúc

1. Kiểm tra mọi task của batch đều **completed** (task Baseline cũng chuyển sang completed khi vẽ xong).
2. Trên web: *Lấy kết quả* → *Đo*. Trang **So sánh** hiện mIoU, click/vật, giây/vật, % thời gian tiết kiệm.
3. Báo leader tên batch đã xong. Không sửa gì thêm trên CVAT sau khi đã *Lấy kết quả*.

**Nếu nút trên web lỗi** (CVAT không phản hồi…): báo leader, dùng đường làm tay – leader export từ CVAT rồi
*Upload file* trên web. Không tự tạo lại task.

---

## Tóm tắt 1 dòng
Tạo batch `experiment` (A vẽ tay H1, B vẽ tay H2) → A: vẽ tay trước, B: sửa AI trước → Pilot: Đỏ → Vàng → Xanh mẫu
→ tự duyệt ảnh Đỏ + ảnh mẫu → completed → Lấy kết quả → Đo.
