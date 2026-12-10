def test_health(anon_client):
    r = anon_client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "contract_version": "1.2.0", "allow_signup": True,
                        "cvat_allowed_hosts": ["cvat.edufun.ai", "app.cvat.ai"],
                        "cvat_servers": ["https://cvat.edufun.ai", "https://app.cvat.ai"]}


def test_unknown_route_detail(client):
    r = client.get("/khong-co")
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}


def test_cors_localhost_5173(client):
    r = client.options(
        "/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_extra_origin(db, monkeypatch):
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("CORS_ORIGINS", "https://demo.example.com, https://b.example.com")
    get_settings.cache_clear()
    with TestClient(create_app()) as c:
        r = c.options(
            "/health",
            headers={"Origin": "https://demo.example.com", "Access-Control-Request-Method": "GET"},
        )
    assert r.headers["access-control-allow-origin"] == "https://demo.example.com"


def test_error_handlers_shape(db):
    from fastapi.testclient import TestClient

    from app.errors import BadGateway, Conflict, NotFound
    from app.main import create_app

    app = create_app()

    @app.get("/_t/{kind}")
    def boom(kind: str):
        raise {"404": NotFound("Không có batch 9"), "409": Conflict("sai trạng thái"),
               "502": BadGateway("CVAT không phản hồi")}[kind]

    with TestClient(app) as c:
        assert c.get("/_t/404").json() == {"detail": "Không có batch 9"}
        assert c.get("/_t/409").status_code == 409
        assert c.get("/_t/502").status_code == 502


def test_db_dependency_commits_before_response():
    """Endpoint dùng DB qua alias Conn (scope='function') → commit TRƯỚC khi gửi phản hồi."""
    from pathlib import Path
    from typing import get_args

    from app.db.session import Conn, get_conn

    dep = get_args(Conn)[1]
    assert dep.dependency is get_conn and dep.scope == "function"
    routers = Path(__file__).resolve().parents[1] / "app" / "routers"
    for f in routers.glob("*.py"):
        assert "Depends(get_conn" not in f.read_text(encoding="utf-8"), f.name
