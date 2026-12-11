"""Gọi CVAT bằng kết nối CỦA NGƯỜI DÙNG (SRS 2.5 FR-B17). Mỗi người dùng một client với token riêng.

Lỗi:
- CVAT từ chối token (HTTP 401) → CvatAuthError: service đánh dấu kết nối `invalid` và trả 409.
- Lỗi khác / mạng → BadGateway (502), thông báo đã lọc token (SEC-12).
"""
from __future__ import annotations

import csv
import io
import json
import logging
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Callable, Protocol

import httpx

from app.errors import BadGateway, Invalid
from app.security import redact
from app.services import cvat_conn

log = logging.getLogger("m26.cvat")
LABELS_JSON = Path(__file__).resolve().parents[3] / "cvat" / "labels.json"


class CvatAuthError(Exception):
    """CVAT trả 401: token hết hạn / bị thu hồi."""


class CvatClient(Protocol):
    def find_projects(self, name: str) -> list[int]: ...
    def create_project(self, name: str, labels: list[dict]) -> int: ...
    def project_exists(self, project_id: int) -> bool: ...
    def project_url(self, project_id: int) -> str: ...
    def create_task(self, name: str, project_id: int, image_paths: list[str]) -> int: ...
    def import_coco(self, task_id: int, coco_path: str) -> None: ...
    def get_jobs(self, task_id: int) -> list[dict]: ...
    def get_frame_names(self, task_id: int) -> list[str]: ...
    def export_coco(self, task_id: int, out_path: str) -> None: ...
    def export_events(self, task_id: int, out_path: str) -> None: ...
    def task_url(self, task_id: int) -> str: ...
    def server_info(self) -> dict: ...


def labels() -> list[dict]:
    return json.loads(LABELS_JSON.read_text(encoding="utf-8"))


class SdkCvatClient:
    """cvat-sdk==2.76.0 trên workspace cá nhân của người dùng (không organization)."""

    def __init__(self, url: str, token: str):
        self.url = url
        self._token = token
        self._client = None

    # -------------------------------------------------------------- tiện ích
    def _sdk(self):
        if self._client is None:
            from cvat_sdk import make_client

            self._client = make_client(self.url, access_token=self._token)
        return self._client

    def _call(self, what: str, fn: Callable):
        try:
            return fn()
        except CvatAuthError:
            raise
        except Exception as e:  # noqa: BLE001 – chuyển mọi lỗi SDK/HTTP thành lỗi API đã lọc token
            status = getattr(e, "status", None) or getattr(getattr(e, "response", None), "status_code", None)
            if status == 401:
                raise CvatAuthError() from None
            if status in (403, 404):
                raise Invalid(f"CVAT: không có quyền hoặc không tìm thấy ({what})") from None
            log.warning("CVAT lỗi khi %s: %s", what, redact(str(e), self._token)[:300])
            raise BadGateway(f"CVAT lỗi khi {what} – thử lại hoặc dùng đường làm tay") from None

    def _http(self) -> httpx.Client:
        return httpx.Client(base_url=self.url, timeout=60, follow_redirects=False,
                            headers=cvat_conn.auth_headers(self._token))

    # -------------------------------------------------------------- API
    def find_projects(self, name: str) -> list[int]:
        """Id các project (của tài khoản này) có đúng tên `name`."""
        return self._call("tìm project", lambda: [p.id for p in self._sdk().projects.list() if p.name == name])

    def create_project(self, name: str, labels_: list[dict]) -> int:
        def run():
            spec = {"name": name, "labels": [{"name": l["name"], "color": l.get("color"), "type": l.get("type", "any"),
                                               "attributes": []} for l in labels_]}
            return self._sdk().projects.create(spec=spec).id

        return self._call("tạo project", run)

    def project_exists(self, project_id: int) -> bool:
        """Project còn trên CVAT không (người dùng có thể đã xoá tay)."""
        def run():
            try:
                self._sdk().projects.retrieve(project_id)
                return True
            except Exception as e:  # noqa: BLE001
                status = getattr(e, "status", None) or getattr(getattr(e, "response", None), "status_code", None)
                if status in (403, 404):
                    return False
                raise

        return self._call("kiểm tra project", run)

    def project_url(self, project_id: int) -> str:
        return f"{self.url}/projects/{project_id}"

    def server_info(self) -> dict:
        """{url, version, sam2} – best-effort: lỗi nào (trừ token hỏng) cũng chỉ để trường đó là None.
        sam2: server có hàm Nuclio họ SAM (interactor) hay không; None = không hỏi được (vd. chưa cài Nuclio)."""
        info: dict = {"url": self.url.rstrip("/"), "version": None, "sam2": None}
        try:
            with self._http() as c:
                r = c.get("/api/server/about")
                if r.status_code == 401:
                    raise CvatAuthError()
                if r.is_success:
                    info["version"] = (r.json() or {}).get("version")
                r = c.get("/api/lambda/functions")
                if r.is_success:
                    fns = r.json()
                    if isinstance(fns, dict):
                        fns = fns.get("results", [])
                    info["sam2"] = any("sam" in f"{f.get('id', '')} {f.get('name', '')}".lower()
                                       for f in fns if isinstance(f, dict))
        except CvatAuthError:
            raise
        except Exception as e:  # noqa: BLE001 – không chặn đẩy/lấy kết quả vì thiếu thông tin phụ
            log.warning("Không đọc được thông tin server CVAT: %s", redact(str(e), self._token)[:200])
        return info

    def create_task(self, name: str, project_id: int, image_paths: list[str]) -> int:
        def run():
            task = self._sdk().tasks.create_from_data(
                # segment_size = số ảnh → đúng 1 job/task (SRS 8.2), không để CVAT tự chia
                spec={"name": name, "project_id": project_id, "segment_size": len(image_paths)},
                resources=image_paths,
                data_params={"sorting_method": "predefined", "image_quality": 90},
            )
            return task.id

        return self._call("tạo task", run)

    def import_coco(self, task_id: int, coco_path: str) -> None:
        self._call("import nhãn COCO",
                   lambda: self._sdk().tasks.retrieve(task_id).import_annotations("COCO 1.0", coco_path))

    def get_jobs(self, task_id: int) -> list[dict]:
        def run():
            # Gọi trực tiếp /api/jobs với timeout ngắn (4s, không retry 3 lần qua /api/server/about như make_client)
            # để tránh làm treo GET /batches/{id} khi CVAT tắt hoặc chậm.
            r = None
            with httpx.Client(base_url=self.url, timeout=4.0, follow_redirects=False) as c:
                for scheme in ("Bearer", "Token"):
                    r = c.get("/api/jobs", params={"task_id": task_id, "page_size": 100},
                              headers=cvat_conn.auth_headers(self._token, scheme))
                    if r.status_code != 401:
                        break
            assert r is not None
            if r.status_code == 401:
                raise CvatAuthError()
            if r.status_code in (403, 404):
                raise Invalid(f"CVAT: không có quyền hoặc không tìm thấy (đọc job)")
            r.raise_for_status()
            data = r.json()
            jobs = data.get("results", data) if isinstance(data, dict) else data
            return sorted(
                (
                    {
                        "id": int(j["id"]),
                        "start_frame": int(j.get("start_frame", 0)),
                        "stop_frame": int(j.get("stop_frame", 0)),
                        "stage": str(j.get("stage") or ""),
                        "state": str(j.get("state") or ""),
                    }
                    for j in jobs
                ),
                key=lambda j: j["start_frame"],
            )

        return self._call("đọc job", run)

    def get_frame_names(self, task_id: int) -> list[str]:
        return self._call("đọc danh sách ảnh",
                          lambda: [Path(f.name).name for f in self._sdk().tasks.retrieve(task_id).get_frames_info()])

    def export_coco(self, task_id: int, out_path: str) -> None:
        def run():
            with tempfile.TemporaryDirectory() as d:
                z = Path(d) / "export.zip"
                self._sdk().tasks.retrieve(task_id).export_dataset("COCO 1.0", z, include_images=False)
                with zipfile.ZipFile(z) as zf:
                    name = next(n for n in zf.namelist() if n.endswith(".json"))
                    Path(out_path).write_bytes(zf.read(name))

        self._call("export nhãn", run)

    def export_events(self, task_id: int, out_path: str) -> None:
        """POST /api/events/export → chờ /api/requests/{rq_id} → tải file (đã thử ở A-03)."""
        def run():
            with self._http() as h:
                r = h.post("/api/events/export", params={"task_id": task_id})
                if r.status_code == 401:
                    raise CvatAuthError()
                r.raise_for_status()
                rq_id = r.json().get("rq_id")
                url = None
                for _ in range(90):
                    st = h.get(f"/api/requests/{rq_id}").json()
                    if st.get("status") == "finished":
                        url = st.get("result_url")
                        break
                    if st.get("status") == "failed":
                        raise BadGateway("CVAT không export được log sự kiện")
                    time.sleep(2)
                if url is None:
                    raise BadGateway("CVAT export log quá lâu – thử lại")
                d = h.get(url)
                d.raise_for_status()
                Path(out_path).write_text(json.dumps(parse_events(d.content), ensure_ascii=False), encoding="utf-8")

        self._call("export log sự kiện", run)

    def task_url(self, task_id: int) -> str:
        return f"{self.url}/tasks/{task_id}"


def parse_events(content: bytes) -> list[dict]:
    """File log CVAT (CSV hoặc JSON / JSON Lines) → list dict."""
    text = content.decode("utf-8", errors="replace").strip()
    if not text:
        return []
    if text[0] in "[{":
        try:
            data = json.loads(text)
            return data if isinstance(data, list) else data.get("results", [data])
        except json.JSONDecodeError:
            return [json.loads(line) for line in text.splitlines() if line.strip()]
    return list(csv.DictReader(io.StringIO(text)))


# Test thay FACTORY bằng CVAT giả
FACTORY: Callable[[str, str], CvatClient] = SdkCvatClient


def for_user(conn, user_id: int) -> CvatClient:
    """Client CVAT của người dùng (chưa nối / token invalid → 409 hướng dẫn sang trang Kết nối CVAT)."""
    url, token = cvat_conn.credentials(conn, user_id)
    return FACTORY(url, token)
