"""CVAT giả cho test (thay app.services.cvat_client.FACTORY)."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from app.errors import BadGateway, Invalid
from app.services.cvat_client import CvatAuthError

DATA = Path(__file__).parent / "data"


class FakeCvat:
    """Một 'server CVAT' dùng chung; mỗi lần FACTORY(url, token) trả một FakeClient gắn token."""

    def __init__(self):
        self.projects: dict[int, SimpleNamespace] = {}      # id → project (id, name, owner)
        self.next_project = 900
        self.tasks: dict[int, SimpleNamespace] = {}         # id → task
        self.next_id = 141
        self.fail_on: set[str] = set()                      # tên method hoặc tên task → BadGateway
        self.revoked: set[str] = set()                      # token bị thu hồi → CvatAuthError
        self.exports: dict[str, tuple[dict, list]] = {}    # kind → (coco, events) trả về khi export
        self.job_state = ("annotation", "new")
        self.reverse_frames = False                         # mô phỏng CVAT không giữ thứ tự upload
        self.server = {"version": "2.76.0", "sam2": True}  # /api/server/about + có hàm SAM2 (Nuclio)

    def factory(self, url: str, token: str) -> "FakeClient":
        return FakeClient(self, url, token)

    def by_name(self, name: str) -> SimpleNamespace:
        return next(t for t in self.tasks.values() if t.name == name)

    def names(self) -> list[str]:
        return [t.name for t in self.tasks.values()]

    def project_names(self, token: str) -> dict[str, int]:
        return {p.name: p.id for p in self.projects.values() if p.owner == token}


class FakeClient:
    def __init__(self, srv: FakeCvat, url: str, token: str):
        self.srv, self.url, self.token = srv, url, token

    def _check(self, method: str, task_name: str | None = None):
        if self.token in self.srv.revoked:
            raise CvatAuthError()
        if method in self.srv.fail_on or (task_name and task_name in self.srv.fail_on):
            raise BadGateway(f"CVAT lỗi khi {method}")

    def _task(self, task_id: int) -> SimpleNamespace:
        t = self.srv.tasks.get(task_id)
        if t is None or t.owner != self.token:
            raise Invalid("CVAT: không có quyền hoặc không tìm thấy (task)")
        return t

    def find_projects(self, name):
        self._check("find_projects")
        return [p.id for p in self.srv.projects.values() if p.owner == self.token and p.name == name]

    def create_project(self, name, labels):
        self._check("create_project")
        pid = self.srv.next_project
        self.srv.next_project += 1
        self.srv.projects[pid] = SimpleNamespace(id=pid, name=name, owner=self.token, labels=labels)
        return pid

    def project_exists(self, project_id):
        self._check("project_exists")
        p = self.srv.projects.get(project_id)
        return p is not None and p.owner == self.token

    def project_url(self, project_id):
        return f"{self.url}/projects/{project_id}"

    def create_task(self, name, project_id, image_paths):
        self._check("create_task", name)
        tid = self.srv.next_id
        self.srv.next_id += 1
        images = [Path(p).name for p in image_paths]
        self.srv.tasks[tid] = SimpleNamespace(id=tid, name=name, project_id=project_id, owner=self.token,
                                              images=images[::-1] if self.srv.reverse_frames else images, coco=None)
        return tid

    def import_coco(self, task_id, coco_path):
        self._check("import_coco")
        self._task(task_id).coco = json.loads(Path(coco_path).read_text(encoding="utf-8"))

    def get_jobs(self, task_id):
        self._check("get_jobs")
        t = self._task(task_id)
        st, state = self.srv.job_state
        return [{"id": t.id * 10, "start_frame": 0, "stop_frame": len(t.images) - 1, "stage": st, "state": state}]

    def get_frame_names(self, task_id):
        self._check("get_frame_names")
        return list(self._task(task_id).images)

    def _kind(self, task_id):
        return self._task(task_id).name.rsplit("_", 1)[-1] if self._task(task_id).name.endswith("_baseline") \
            else "pilot_" + self._task(task_id).name.rsplit("_", 1)[-1]

    def export_coco(self, task_id, out_path):
        self._check("export_coco")
        t = self._task(task_id)
        coco = self.srv.exports.get(self._kind(task_id), (None, None))[0]
        if coco is None:  # mặc định: trả lại đúng COCO đã import (người dùng không sửa) hoặc rỗng
            coco = t.coco or {"images": [{"id": i + 1, "file_name": n, "height": 720, "width": 1280}
                                         for i, n in enumerate(t.images)], "annotations": [], "categories": []}
        Path(out_path).write_text(json.dumps(coco), encoding="utf-8")

    def export_events(self, task_id, out_path):
        self._check("export_events")
        self._task(task_id)
        events = self.srv.exports.get(self._kind(task_id), (None, None))[1] or []
        Path(out_path).write_text(json.dumps(events), encoding="utf-8")

    def task_url(self, task_id):
        return f"{self.url}/tasks/{task_id}"

    def server_info(self):
        self._check("server_info")
        return {"url": self.url.rstrip("/"), **self.srv.server}
