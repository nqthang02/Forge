# Kết quả các vòng (p6_rounds.py, chạy trên Colab)

Mỗi vòng một thư mục, chép từ Google Drive `MyDrive/m26_rounds/` sau khi vòng đó xong:

| Thư mục | Chép vào |
|---|---|
| `vong_1/` | `summary.json`, `round_0.json` (GĐ0: v0 → v1), `round_1.json` |
| `vong_2/` | `summary.json` (bản mới, có cả vòng 1–2), `round_2.json` |
| `vong_N/` | `summary.json`, `round_N.json` |

`summary.json` luôn chứa bảng của MỌI vòng tới lúc đó → bản trong thư mục vòng mới nhất là đầy đủ nhất.
Model (`*.pt`, `*.joblib`) KHÔNG để ở đây (nặng, không commit) – giữ trên Drive `m26_rounds/vong_N/models/`.
