"""Chạy API M26 thật + PostgreSQL thật, chỉ CVAT là giả – để test Postman / Frontend khi không có CVAT.

Chạy trong thư mục backend:   .venv/Scripts/python postman/run_api_mockcvat.py
- API: http://localhost:8000 (giống uvicorn), DB theo DATABASE_URL trong .env
- CVAT giả: http://localhost:8081, token hợp lệ = chuỗi bắt đầu bằng "good" (>= 10 ký tự)
- Đẩy/lấy kết quả dùng FakeCvat của bộ test (tests/fakes.py), không gọi CVAT thật
CHỈ DÙNG KHI DEV. Không chạy trên máy demo.
"""
import os, sys, threading, json
from http.server import BaseHTTPRequestHandler, HTTPServer
os.environ["ALLOW_INSECURE_CVAT"] = "1"
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

class Stub(BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization", "")
        tok = auth.split(" ", 1)[-1]
        if self.path == "/api/users/self" and tok.startswith("good"):
            body = json.dumps({"id": 77, "username": "hoainam_cvat"}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body)
        elif self.path == "/api/users/self" and tok.startswith("redirect"):
            self.send_response(302); self.send_header("Location", "https://evil.example/"); self.end_headers()
        else:
            self.send_response(401); self.end_headers()
    def log_message(self, *a): pass

threading.Thread(target=HTTPServer(("127.0.0.1", 8081), Stub).serve_forever, daemon=True).start()

from app.services import cvat_client
from tests.fakes import FakeCvat
SRV = FakeCvat()
cvat_client.FACTORY = SRV.factory

import uvicorn
from app.main import app
uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
