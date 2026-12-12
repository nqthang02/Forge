"""CvatClient theo người dùng (SRS 2.5 FR-B17)."""
import pytest

from app.errors import BadGateway, Conflict
from app.services import cvat_client
from app.services.cvat_client import CvatAuthError, SdkCvatClient, parse_events


def test_for_user_requires_connection(client, db, fake_cvat):
    with pytest.raises(Conflict, match="Kết nối CVAT"):
        cvat_client.for_user(db, client.user["id"])


def test_for_user_uses_own_token(two_users, db, fake_cvat, connect_cvat):
    a, b = two_users
    ta, tb = connect_cvat(a), connect_cvat(b)
    ca, cb = cvat_client.for_user(db, a.user["id"]), cvat_client.for_user(db, b.user["id"])
    assert (ca.token, cb.token) == (ta, tb) and ca.url == "https://cvat.edufun.ai"


def test_fake_projects_per_owner(fake_cvat):
    c1 = fake_cvat.factory("https://cvat.edufun.ai", "t1")
    pid = c1.create_project("lo1", [])
    assert c1.find_projects("lo1") == [pid] and c1.project_exists(pid)
    c2 = fake_cvat.factory("https://cvat.edufun.ai", "t2")
    assert c2.find_projects("lo1") == [] and not c2.project_exists(pid)  # không thấy project người khác


def test_sdk_project_exists_false_on_404(monkeypatch):
    c = SdkCvatClient("https://cvat.edufun.ai", "tok")

    class _Projects:
        def retrieve(self, pid):
            raise _Boom(404, "not found")

    monkeypatch.setattr(c, "_sdk", lambda: type("S", (), {"projects": _Projects()})())
    assert c.project_exists(5) is False


def test_fake_other_owner_cannot_read(fake_cvat):
    from app.errors import Invalid

    tid = fake_cvat.factory("u", "t1").create_task("x", 1, ["a.jpg"])
    with pytest.raises(Invalid):
        fake_cvat.factory("u", "t2").get_jobs(tid)


class _Boom(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status = status


def test_sdk_errors_mapped_and_redacted(caplog):
    c = SdkCvatClient("https://cvat.edufun.ai", "SIEU-BI-MAT-123456")
    with pytest.raises(CvatAuthError):
        c._call("x", lambda: (_ for _ in ()).throw(_Boom(401, "unauthorized")))
    with pytest.raises(BadGateway) as e:
        c._call("tạo task", lambda: (_ for _ in ()).throw(_Boom(500, "lỗi với token SIEU-BI-MAT-123456")))
    assert "SIEU-BI-MAT-123456" not in str(e.value) and "SIEU-BI-MAT-123456" not in caplog.text


def test_parse_events_formats():
    assert parse_events(b'[{"a": 1}]') == [{"a": 1}]
    assert parse_events(b'{"a": 1}\n{"a": 2}\n') == [{"a": 1}, {"a": 2}]
    assert parse_events(b"scope,timestamp\nclick:element,2026-12-06T10:00:00Z\n") == [
        {"scope": "click:element", "timestamp": "2026-12-06T10:00:00Z"}]
    assert parse_events(b"") == []


def test_labels_file():
    names = [l["name"] for l in cvat_client.labels()]
    assert names == ["pedestrian", "rider", "car", "truck", "bus", "train", "motorcycle", "bicycle"]


def _sdk_with(monkeypatch, routes: dict):
    import httpx

    from app.services.cvat_client import SdkCvatClient

    def handler(req):
        st, body = routes.get(req.url.path, (404, {}))
        return httpx.Response(st, json=body)

    c = SdkCvatClient("https://cvat.example.org/", "tok-secret")
    monkeypatch.setattr(c, "_http", lambda: httpx.Client(base_url="https://cvat.example.org", transport=httpx.MockTransport(handler)))
    return c


def test_sdk_server_info_reads_version_and_sam2(monkeypatch):
    c = _sdk_with(monkeypatch, {"/api/server/about": (200, {"version": "2.82.0"}),
                                "/api/lambda/functions": (200, [{"id": "pth-facebookresearch-sam2", "kind": "interactor"}])})
    assert c.server_info() == {"url": "https://cvat.example.org", "version": "2.82.0", "sam2": True}
    c = _sdk_with(monkeypatch, {"/api/server/about": (200, {"version": "2.76.0"}), "/api/lambda/functions": (200, [])})
    assert c.server_info()["sam2"] is False


def test_sdk_server_info_best_effort(monkeypatch):
    import pytest

    from app.services.cvat_client import CvatAuthError

    c = _sdk_with(monkeypatch, {"/api/server/about": (200, {"version": "2.76.0"}), "/api/lambda/functions": (503, {})})
    assert c.server_info()["sam2"] is None  # chưa cài Nuclio → không rõ, không lỗi
    c = _sdk_with(monkeypatch, {"/api/server/about": (401, {})})
    with pytest.raises(CvatAuthError):
        c.server_info()
