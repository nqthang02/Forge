"""Toàn luồng SRS 4.2 bản 2.5 với 2 người dùng cá nhân, Pipeline giả + CVAT giả (thí nghiệm chéo mục 9.2)."""
from tests.conftest import CVAT_TOKEN, register
from tests.helpers import assert_matches_example


def test_two_users_full_flow(anon_client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, fake_cvat_http):
    from tests.conftest import _new_client

    names = [f"e{i:02d}.jpg" for i in range(10)]
    make_split("experiment", names)
    results = {}
    with _new_client() as a, _new_client() as b:
        for c, email, half in ((a, "a@m26.vn", "H1"), (b, "b@m26.vn", "H2")):
            me = register(c, email)
            assert_matches_example(me, "19-auth-register")
            # nối CVAT qua endpoint 23 thật (server CVAT giả qua HTTP); token mã hóa riêng theo từng người dùng
            r = c.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": CVAT_TOKEN})
            assert r.status_code == 200 and r.json()["connected"]
            assert_matches_example(c.get("/auth/me").json(), "22-auth-me")

            bid = c.post("/batches", json={"name": f"exp-{email[0]}", "split": "experiment",
                                           "baseline_half": half}).json()["id"]
            assert c.get(f"/batches/{bid}").json()["status"] == "validated"
            assert c.post(f"/batches/{bid}/run").json()["status"] == "ai_running"
            assert c.get(f"/batches/{bid}").json()["status"] == "ai_done"
            assert_matches_example(c.get(f"/batches/{bid}/images").json(), "07-batch-images")
            assert c.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
            for t in c.get(f"/batches/{bid}").json()["cvat_tasks"]:  # log có thao tác (preflight chặn log rỗng)
                fake_cvat.exports[t["kind"]] = (None, [{"job_id": 1, "frame": 0, "user": email, "timestamp": ts,
                                                        "type": "click"} for ts in (0, 4)])
            assert c.post(f"/batches/{bid}/cvat/pull").json()["status"] == "results_pulled"
            assert c.post(f"/batches/{bid}/measure").json()["status"] == "measured"
            cmp_ = c.get(f"/metrics/compare?batch_id={bid}").json()
            assert cmp_["baseline_source"] == {"kind": "this_batch", "batch_id": bid}
            results[email] = (bid, half)

        # chéo: Baseline của A là nửa H1, của B là nửa H2 → hai tập Baseline không giao nhau và phủ đủ 10 ảnh
        base_a = set(fake_cvat.by_name("exp-a_baseline").images)
        base_b = set(fake_cvat.by_name("exp-b_baseline").images)
        assert base_a and base_b and not base_a & base_b and base_a | base_b == set(names)

        # cô lập: không ai thấy batch của người kia ở bất kỳ bước nào
        bid_a, bid_b = results["a@m26.vn"][0], results["b@m26.vn"][0]
        assert [x["id"] for x in a.get("/batches").json()] == [bid_a]
        assert [x["id"] for x in b.get("/batches").json()] == [bid_b]
        for path in (f"/batches/{bid_b}", f"/metrics/compare?batch_id={bid_b}", f"/batches/{bid_b}/images"):
            assert a.get(path).status_code == 404

        # đăng xuất → mất quyền
        assert a.post("/auth/logout").status_code == 204
        assert a.get(f"/batches/{bid_a}").status_code == 401
