# Hướng dẫn host CVAT trên máy của bạn và mở cho mọi người dùng qua Internet

Tài liệu này dành cho **người host CVAT trên một máy Windows khác**. Làm xong, bạn sẽ có:

- CVAT chạy trên máy bạn (bằng Docker);
- một link `https://....trycloudflare.com` để người khác mở CVAT từ bất cứ đâu;
- web M26 của nhóm nối được vào CVAT này.

Thời gian: khoảng 30–45 phút cho lần đầu (phần lớn là chờ tải). Mỗi lần bật lại máy chỉ mất khoảng 2 phút (xem mục 7).

> Đọc hết một lượt trước khi làm. Làm **đúng thứ tự**. Mỗi bước đều có mục **Kiểm tra**: chưa đạt thì đừng sang bước sau.

---
### Đến bước 3 luôn nhá anh

## Mục lục

1. [Chuẩn bị máy](#1-chuẩn-bị-máy)
2. [Cài CVAT](#2-cài-cvat)
3. [CVAT nằm ở đâu trên máy? (quan trọng)](#3-cvat-nằm-ở-đâu-trên-máy-quan-trọng)
4. [Tạo file cấu hình bổ sung cho CVAT](#4-tạo-file-cấu-hình-bổ-sung-cho-cvat)
5. [Mở CVAT ra Internet bằng Cloudflare Tunnel](#5-mở-cvat-ra-internet-bằng-cloudflare-tunnel)
6. [Tạo tài khoản cho mọi người và nối với web M26](#6-tạo-tài-khoản-cho-mọi-người-và-nối-với-web-m26)
7. [Mỗi lần bật lại máy](#7-mỗi-lần-bật-lại-máy)
8. [Lỗi thường gặp](#8-lỗi-thường-gặp)
9. [Bảng ghi nhớ](#9-bảng-ghi-nhớ)

---

## 1. Chuẩn bị máy

### Yêu cầu

| | Tối thiểu | Nên có |
|---|---|---|
| Hệ điều hành | Windows 10/11 64-bit | |
| RAM | 8 GB | 16 GB |
| Ổ C còn trống | 15 GB | 25 GB |
| Mạng | Ổn định | Dây LAN |

### Bỏ ở dưới đi đến luôn bước 

### Cài 3 phần mềm

Mở **PowerShell** (bấm Start, gõ `PowerShell`, Enter) rồi chạy **từng dòng**:

```powershell
winget install --id Docker.DockerDesktop
```
```powershell
winget install --id Git.Git
```
```powershell
winget install --id Cloudflare.cloudflared
```

Nếu `winget` hỏi đồng ý điều khoản thì gõ `Y` rồi Enter.

**Sau khi cài xong, khởi động lại máy** (Docker cần bật WSL2).

### Bật Docker Desktop

1. Mở **Docker Desktop** từ menu Start.
2. Lần đầu nó có thể hỏi bật WSL2 hoặc đăng nhập: bấm đồng ý; phần đăng nhập có thể bấm **Skip**.
3. Đợi góc dưới bên trái hiện **Engine running** (màu xanh).

**Kiểm tra:** mở PowerShell **mới** rồi chạy:

```powershell
docker version
```
```powershell
cloudflared --version
```

- `docker version` phải in ra cả phần **Client** và **Server**. Nếu chỉ có Client: Docker Desktop chưa chạy xong, đợi thêm.
- `cloudflared --version` in ra số phiên bản là được. Nếu báo không tìm thấy lệnh: đóng PowerShell, mở lại rồi thử lại.

---

## 2. Cài CVAT

Chúng ta cài CVAT vào thư mục cố định **`C:\cvat-local`** để sau này dễ tìm.

> **Máy đã cài CVAT từ trước?** Bỏ qua mục này, sang ngay [mục 3](#3-cvat-nằm-ở-đâu-trên-máy-quan-trọng) để tìm xem CVAT cũ nằm ở đâu.
> Cách kiểm tra nhanh: mở http://localhost:8080. Thấy trang đăng nhập CVAT nghĩa là máy đã có CVAT.

### Bước 2.1: Tải mã nguồn CVAT

```powershell
cd C:\; git clone --depth 1 --branch v2.83.0 https://github.com/cvat-ai/cvat.git cvat-local
```

**Kiểm tra:** mở File Explorer, vào `C:\cvat-local`, phải thấy file `docker-compose.yml`.

### Bước 2.2: Chạy CVAT

```powershell
cd C:\cvat-local; docker compose up -d
```

- Lần đầu Docker tải khoảng 3–5 GB, mất 10–20 phút. Cứ để chạy.
- Xong sẽ thấy nhiều dòng `Container cvat_... Started`.

**Kiểm tra:** đợi thêm khoảng 1–2 phút rồi mở http://localhost:8080. Phải thấy **trang đăng nhập CVAT**.

Nếu trang chưa lên, đợi thêm rồi tải lại. Vẫn không được thì xem [mục 8](#8-lỗi-thường-gặp).

### Bước 2.3: Tạo tài khoản admin

```powershell
docker exec -it cvat_server bash -ic "python3 ~/manage.py createsuperuser"
```

Lệnh sẽ hỏi lần lượt:

- `Username`: tên đăng nhập, ví dụ `admin`;
- `Email address`: có thể bỏ trống, bấm Enter;
- `Password`: gõ mật khẩu (khi gõ màn hình **không hiện gì** là bình thường), Enter, rồi gõ lại lần nữa.

> Đặt **mật khẩu mạnh** (≥ 12 ký tự, có chữ hoa, số, ký tự đặc biệt), vì trang đăng nhập CVAT sẽ mở công khai trên Internet. Ghi mật khẩu vào nơi an toàn.

**Kiểm tra:** vào http://localhost:8080 và đăng nhập bằng tài khoản vừa tạo.

---

## 3. CVAT nằm ở đâu trên máy? (quan trọng)

Các bước sau cần **2 thông tin**:

| Thông tin | Là gì | Nếu cài theo mục 2 |
|---|---|---|
| **Thư mục CVAT** | Nơi chứa file `docker-compose.yml` của CVAT | `C:\cvat-local` |
| **Tên project Docker** | Tên Docker đặt cho bộ container CVAT | `cvat` |

Nếu bạn **cài theo mục 2** thì dùng luôn hai giá trị ở cột cuối.

Nếu máy **đã có CVAT từ trước** (do bạn hoặc người khác cài), hoặc bạn không chắc, hãy hỏi Docker. Docker luôn biết CVAT đang chạy được khởi động từ đâu:

```powershell
docker inspect cvat_server | Select-String "compose.project"
```

Kết quả có dạng:

```
"com.docker.compose.project": "cvat",
"com.docker.compose.project.config_files": "C:\\cvat-local\\docker-compose.yml",
"com.docker.compose.project.working_dir": "C:\\cvat-local",
```

Cách đọc:

- dòng `"com.docker.compose.project"` → **tên project**, ở ví dụ trên là `cvat`;
- dòng `"com.docker.compose.project.working_dir"` → **thư mục CVAT**, ở ví dụ trên là `C:\cvat-local`. Docker in hai dấu `\\`, bạn đọc thành một dấu `\`.

> Ví dụ thực tế: trên máy đang host web M26, CVAT nằm ở `H:\VinUni\cvat-tool` và tên project là `cvat281`. Mỗi máy có thể khác nhau, nên **luôn kiểm tra bằng lệnh trên**, đừng đoán.

**Ghi hai giá trị này lại.** Từ đây trở đi:

- `<THƯ_MỤC_CVAT>` = thư mục CVAT của bạn;
- `<TÊN_PROJECT>` = tên project của bạn.

> **Quy tắc vàng:** mọi lệnh `docker compose` cho CVAT đều phải chạy **trong `<THƯ_MỤC_CVAT>`** và có **`-p <TÊN_PROJECT>`**.
> Thiếu `-p`, Docker sẽ tìm cách dựng **một CVAT thứ hai** và báo lỗi `Conflict. The container name ... is already in use`.

Nếu lệnh `docker inspect` báo `No such object: cvat_server` nghĩa là CVAT chưa chạy: làm lại [mục 2](#2-cài-cvat).

---

## 4. Tạo file cấu hình bổ sung cho CVAT

File này sửa trước 2 lỗi chắc chắn gặp khi mở CVAT qua Cloudflare:

- lỗi **403** khi bấm Logout, và CVAT **không ghi được log** clicks/thời gian (nhóm cần log này để đo kết quả thí nghiệm);
- lỗi **404** khi mở `http://localhost:8080` sau khi đã đặt link công khai.

### Bước 4.1: Mở file

1. Mở File Explorer, vào `<THƯ_MỤC_CVAT>`.
2. Tìm file **`docker-compose.override.yml`**.
   - Nếu **có sẵn**: chuột phải → *Open with* → **Notepad**.
   - Nếu **chưa có**: mở Notepad, lưu file mới vào `<THƯ_MỤC_CVAT>` với tên `docker-compose.override.yml`. Khi lưu, ô *Save as type* chọn **All files (\*.\*)** để Notepad không tự thêm đuôi `.txt`.

### Bước 4.2: Dán nội dung

Xóa hết nội dung cũ trong file (nếu có), rồi dán **nguyên văn** đoạn dưới:

```yaml
services:
  traefik:
    environment:
      TRAEFIK_ENTRYPOINTS_web_FORWARDEDHEADERS_TRUSTEDIPS: "172.16.0.0/12,127.0.0.1/32"
  cvat_server:
    labels:
      traefik.http.routers.cvat.rule: >-
        (Host(`${CVAT_HOST:-localhost}`) || Host(`localhost`)) &&
        (PathPrefix(`/api/`) || PathPrefix(`/static/`) || PathPrefix(`/admin`) || PathPrefix(`/django-rq`))
  cvat_ui:
    labels:
      traefik.http.routers.cvat-ui.rule: Host(`${CVAT_HOST:-localhost}`) || Host(`localhost`)
```

Lưu file (`Ctrl+S`).

> **Chú ý khi dán:**
> - Giữ nguyên thụt lề bằng **dấu cách**, không dùng phím Tab.
> - Dấu `` ` `` (nằm cạnh phím số 1) khác dấu nháy đơn `'`. Copy nguyên văn thì không lo sai.
> - Nếu file cũ có nội dung khác do người khác thêm vào: đừng xóa, hãy gửi nội dung đó cho người host web M26 xem trước.

**Kiểm tra:** chạy lệnh dưới. Lệnh chỉ đọc cấu hình, không thay đổi gì:

```powershell
cd <THƯ_MỤC_CVAT>; docker compose -p <TÊN_PROJECT> config --quiet
```

Lệnh **không in ra gì** là file đúng. Nếu báo lỗi `yaml: ...` thì thụt lề bị sai: dán lại.

---

## 5. Mở CVAT ra Internet bằng Cloudflare Tunnel

### Bước 5.1: Mở tunnel

Mở **một cửa sổ PowerShell riêng** rồi chạy:

```powershell
cloudflared tunnel --url http://localhost:8080
```

Sau vài giây sẽ hiện một khung như sau:

```
Your quick Tunnel has been created! Visit it at ...
https://ten-ngau-nhien-gi-do.trycloudflare.com
```

- **Chép link đó lại**. Đây là **link CVAT công khai**.
- Phần không có `https://`, ví dụ `ten-ngau-nhien-gi-do.trycloudflare.com`, gọi là **`<HOST_CVAT>`**.
- **Không đóng cửa sổ này.** Đóng là link chết.

> Nếu thấy `status 429`: Cloudflare đang giới hạn số lần tạo tunnel. Đợi 2–3 phút rồi chạy lại.

### Bước 5.2: Báo cho CVAT biết link công khai

Mở **một cửa sổ PowerShell khác** rồi chạy. Thay 3 chỗ trong `< >` bằng giá trị của bạn:

```powershell
cd <THƯ_MỤC_CVAT>; $env:CVAT_HOST = "<HOST_CVAT>"; docker compose -p <TÊN_PROJECT> up -d
```

Ví dụ, nếu cài theo mục 2:

```powershell
cd C:\cvat-local; $env:CVAT_HOST = "ten-ngau-nhien-gi-do.trycloudflare.com"; docker compose -p cvat up -d
```

- `<HOST_CVAT>` **không** có `https://` và **không** có dấu `/` ở cuối.
- Docker sẽ tạo lại vài container (`traefik`, `cvat_server`, `cvat_ui`...). Dữ liệu (tài khoản, task) **vẫn giữ nguyên**.
- Nếu thấy cảnh báo `Found orphan containers`: **bỏ qua**, và **tuyệt đối không** thêm `--remove-orphans`.

### Bước 5.3: Kiểm tra

1. Mở link CVAT công khai (`https://<HOST_CVAT>`) trên trình duyệt, đăng nhập admin.
2. Bấm avatar góc phải → **Logout**. Phải quay về trang đăng nhập.
3. Mở http://localhost:8080. Vẫn phải đăng nhập được.
4. Kiểm tra log, không được có lỗi 403:

   ```powershell
   docker logs --since 5m cvat_server | Select-String "403"
   ```

   Lệnh **không in ra gì** là tốt. Nếu thấy dòng `POST /api/auth/logout ... 403` hoặc `POST /api/events ... 403` thì xem lại [mục 4](#4-tạo-file-cấu-hình-bổ-sung-cho-cvat).
5. Thử mở link CVAT công khai bằng **điện thoại dùng 4G** (không dùng Wi-Fi nhà). Mở được nghĩa là người ngoài cũng vào được.

---

## 6. Tạo tài khoản cho mọi người và nối với web M26

### Bước 6.1: Tạo tài khoản cho từng người

**Mỗi người một tài khoản riêng**, để log thí nghiệm không bị lẫn giữa người này với người khác.

1. Đăng nhập CVAT bằng admin, mở `https://<HOST_CVAT>/admin/`.
2. Vào **Users** → **Add user**, nhập username và mật khẩu → **Save**.
3. Ở trang tiếp theo:
   - mục **Groups**: chọn **`user`**, bấm mũi tên → để chuyển sang ô bên phải;
   - giữ tick **Active**;
   - **không** tick *Staff status* và *Superuser status*.
4. Bấm **Save**.
5. Gửi riêng cho từng người: link CVAT, username, mật khẩu.

> Không nên để mọi người tự bấm **Create an account** trên trang CVAT: ai có link cũng tự tạo được tài khoản.

### Bước 6.2: Nối CVAT này với web M26

**Gửi link CVAT công khai cho người đang host web M26** (người gửi tài liệu này). Người đó sẽ:

1. thêm `<HOST_CVAT>` vào cuối dòng `CVAT_ALLOWED_HOSTS=` trong file `.env` của web, ví dụ:
   ```env
   CVAT_ALLOWED_HOSTS=cvat.edufun.ai,app.cvat.ai,ten-ngau-nhien-gi-do.trycloudflare.com
   ```
2. khởi động lại backend của web.

Sau đó từng người vào web M26 → **Cài đặt** → **Kết nối CVAT** → chọn link CVAT của bạn → đăng nhập bằng tài khoản ở Bước 6.1.

> Nếu bạn muốn **tự host luôn cả web M26** trên máy mình: làm theo hướng dẫn deploy của repo `Forge`, rồi chạy `start-host.ps1` ở thư mục gốc repo. Script tự làm toàn bộ mục 5 và tự cập nhật link khi link đổi.

---

## 7. Mỗi lần bật lại máy

Link Quick Tunnel **đổi mỗi lần mở lại tunnel**. Khi bật máy lại, làm theo thứ tự:

1. Mở **Docker Desktop**, đợi **Engine running**. CVAT tự chạy lại theo.
2. Mở tunnel (Bước 5.1) và chép **link mới**:
   ```powershell
   cloudflared tunnel --url http://localhost:8080
   ```
3. Báo link mới cho CVAT (Bước 5.2), trong cửa sổ PowerShell khác:
   ```powershell
   cd <THƯ_MỤC_CVAT>; $env:CVAT_HOST = "<HOST_CVAT_MỚI>"; docker compose -p <TÊN_PROJECT> up -d
   ```
4. Kiểm tra: mở link mới và đăng nhập được.
5. **Gửi link mới cho người host web M26 và cả nhóm.** Người host web M26 cập nhật `CVAT_ALLOWED_HOSTS`, và mọi người **nối lại CVAT** trên web M26 (vì link đã đổi).

> Tắt tunnel thì người khác không vào được nữa, nhưng bạn vẫn dùng CVAT bình thường ở http://localhost:8080.

### Giữ máy chạy ổn định khi cả nhóm đang dùng

- **Không để máy ngủ:** *Settings → System → Power & battery → Screen and sleep*. Ở dòng *When plugged in, put my device to sleep after*, chọn **Never**.
- Cắm sạc, ưu tiên dây LAN.
- Không đóng cửa sổ đang chạy `cloudflared`.

### Tắt CVAT khi không dùng (cho máy nhẹ)

```powershell
cd <THƯ_MỤC_CVAT>; docker compose -p <TÊN_PROJECT> stop
```

Bật lại thì làm lại Bước 5.2. Lệnh `stop` **không xóa dữ liệu**.

> **Không** dùng `docker compose down -v`: lệnh này **xóa toàn bộ dữ liệu** CVAT (tài khoản, task, nhãn).

---

## 8. Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| `docker version` chỉ có Client, không có Server | Docker Desktop chưa chạy xong | Mở Docker Desktop, đợi **Engine running** |
| `Conflict. The container name "/cvat_..." is already in use` | Thiếu `-p <TÊN_PROJECT>` hoặc chạy sai thư mục | Xem lại [mục 3](#3-cvat-nằm-ở-đâu-trên-máy-quan-trọng), chạy lại có `-p` và trong đúng thư mục. Nếu lệnh lỗi vừa tạo network thừa thì xóa bằng `docker network rm cvat_cvat` |
| `http://localhost:8080` không lên ngay sau khi cài | CVAT còn đang khởi động | Đợi 1–2 phút. Vẫn không được thì xem `docker logs cvat_server` |
| Link công khai báo **404 page not found** | Chưa làm Bước 5.2, hoặc `CVAT_HOST` gõ sai | Làm lại Bước 5.2, bỏ `https://` và dấu `/` ở cuối |
| Link công khai không mở được (trang lỗi của Cloudflare, ví dụ 530 / 1033) | Cửa sổ `cloudflared` đã đóng, hoặc CVAT đang tắt | Mở lại tunnel (link sẽ đổi) và làm lại Bước 5.2 |
| Bấm Logout không được; log có `403` | Thiếu dòng `TRUSTEDIPS` trong file override | Làm lại [mục 4](#4-tạo-file-cấu-hình-bổ-sung-cho-cvat), rồi chạy lại Bước 5.2 |
| `docker compose ... config` báo `yaml: ...` | File override sai thụt lề hoặc có ký tự Tab | Dán lại nguyên văn đoạn ở Bước 4.2 |
| `cloudflared` báo `status 429` | Cloudflare giới hạn số lần tạo tunnel | Đợi 2–5 phút rồi chạy lại |
| Web M26 báo **Server CVAT không nằm trong danh sách cho phép** | Người host web M26 chưa thêm `<HOST_CVAT>` vào `.env` hoặc chưa khởi động lại backend | Gửi lại link CVAT cho người host web M26 |
| Quên mật khẩu admin CVAT | | `docker exec -it cvat_server bash -ic "python3 ~/manage.py changepassword <username>"` |
| Máy chậm, quạt kêu to | CVAT dùng khoảng 4–6 GB RAM | Đóng bớt ứng dụng; tắt CVAT khi không dùng (mục 7) |

Gặp lỗi không có trong bảng: chụp màn hình cửa sổ PowerShell, gửi kèm kết quả của 2 lệnh sau cho người host web M26:

```powershell
docker ps --format "{{.Names}}  {{.Status}}"
```
```powershell
docker logs --since 10m cvat_server | Select-String "ERROR|403|500"
```

---

## 9. Bảng ghi nhớ

Điền vào khi làm xong để lần sau khỏi phải tìm:

| | Giá trị của bạn |
|---|---|
| Thư mục CVAT (`<THƯ_MỤC_CVAT>`) | `C:\cvat-local` (hoặc: ............) |
| Tên project Docker (`<TÊN_PROJECT>`) | `cvat` (hoặc: ............) |
| Tài khoản admin CVAT | ............ (mật khẩu: lưu ở nơi an toàn, **không** ghi vào đây) |
| Link CVAT công khai lần gần nhất | https://............trycloudflare.com |

**Ba lệnh hay dùng nhất:**

```powershell
cloudflared tunnel --url http://localhost:8080
```
```powershell
cd <THƯ_MỤC_CVAT>; $env:CVAT_HOST = "<HOST_CVAT>"; docker compose -p <TÊN_PROJECT> up -d
```
```powershell
docker inspect cvat_server | Select-String "compose.project"
```
