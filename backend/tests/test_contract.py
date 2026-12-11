"""Hợp đồng H2: file mẫu api-examples/ phải khớp schema Pydantic mà API thật dùng."""
import pytest
from pydantic import TypeAdapter, ValidationError

from app.schemas import (
    BatchCreate, BatchDetail, BatchSummary, Compare, CvatConnectIn, CvatStatusOut, CvatUrl, GatesOut, Health,
    ImageDetail, ImagePage, InvalidImage, LoginIn, ManualTask, MetricsHistoryPoint, ModelOut, PerImageRow, PreflightOut, RegisterIn,
    StatusOut, UploadOut, UserOut,
)
from tests.helpers import EXAMPLES_DIR, assert_matches_example, keys_tree, load_example, load_file

SCHEMA_OF = {
    "01-health": Health,
    "02-batch-create": BatchDetail,
    "03-batches": list[BatchSummary],
    "04-batch-detail": BatchDetail,
    "05-batch-invalid": list[InvalidImage],
    "06-batch-run": StatusOut,
    "07-batch-images": ImagePage,
    "08-image-detail": ImageDetail,
    "10-cvat-url": CvatUrl,
    "11-cvat-push": StatusOut,
    "12-cvat-tasks": StatusOut,
    "13-cvat-pull": StatusOut,
    "14-cvat-upload": UploadOut,
    "15-measure": StatusOut,
    "16-metrics-compare": Compare,
    "18-models": list[ModelOut],
    "19-auth-register": UserOut,
    "20-auth-login": UserOut,
    "22-auth-me": UserOut,
    "23-me-cvat-put": CvatStatusOut,
    "24-me-cvat-get": CvatStatusOut,
    "26-batch-upload": BatchDetail,
    "27-batch-gates": GatesOut,
    "28-measure-preflight": PreflightOut,
    "29-metrics-per-image": list[PerImageRow],
    "30-metrics-history": list[MetricsHistoryPoint],
}


@pytest.mark.parametrize("name,model", SCHEMA_OF.items())
def test_example_validates(name, model):
    TypeAdapter(model).validate_python(load_example(name))


def test_28_files_exist():
    names = sorted(p.stem for p in EXAMPLES_DIR.glob("*.json"))
    assert len(names) == 31 and names[0] == "00-error" and names[-1] == "30-metrics-history"


def test_every_file_has_method_path_request_response():
    for p in EXAMPLES_DIR.glob("*.json"):
        f = load_file(p.stem)
        assert {"method", "path", "request", "response"} <= set(f), p.name


def test_04_keys_exact():
    assert set(load_example("04-batch-detail")) == {
        "id", "name", "status", "split", "progress", "image_count", "invalid_count", "risk_counts",
        "risk_counts_pilot", "baseline_image_count", "sample_counts", "model_version", "qc_model", "error", "baseline", "baseline_half", "escalated_all_green",
        "cvat_project_url", "cvat_server", "cvat_tasks", "created_at",
    }


def test_alt_responses_validate():
    TypeAdapter(UserOut).validate_python(load_file("22-auth-me")["response_alt"])
    TypeAdapter(CvatStatusOut).validate_python(load_file("24-me-cvat-get")["response_alt"])


def test_examples_never_contain_real_secrets():
    for p in EXAMPLES_DIR.glob("*.json"):
        text = p.read_text(encoding="utf-8")
        assert "password_hash" not in text and "token_enc" not in text and "$argon2" not in text, p.name


def test_request_bodies_validate():
    RegisterIn(**load_file("19-auth-register")["request"])
    LoginIn(**load_file("20-auth-login")["request"])
    CvatConnectIn(**{**load_file("23-me-cvat-put")["request"], "token": "x" * 20})
    BatchCreate(**load_file("02-batch-create")["request"])
    BatchCreate(**load_file("02-batch-create")["request_alt"])
    TypeAdapter(list[ManualTask]).validate_python(load_file("12-cvat-tasks")["request"])


def test_batch_create_requires_one_source():
    for bad in ({"name": "x"}, {"name": "x", "split": "experiment", "image_dir": "d"},
                {"name": "x", "split": "nope"}, {"name": "", "split": "experiment"},
                {"name": "x", "split": "experiment", "baseline_half": "H3"}):
        with pytest.raises(ValidationError):
            BatchCreate(**bad)


def test_manual_task_rejects_bad_kind_and_id():
    for bad in ({"kind": "pilot", "cvat_task_id": 1}, {"kind": "baseline", "cvat_task_id": 0}):
        with pytest.raises(ValidationError):
            ManualTask(**bad)


def test_assert_matches_example_reports_diff():
    good = load_example("04-batch-detail")
    assert_matches_example(good, "04-batch-detail")
    bad = {k: v for k, v in good.items() if k != "progress"} | {"thua": 1}
    with pytest.raises(AssertionError, match="progress"):
        assert_matches_example(bad, "04-batch-detail")
    assert "cvat_tasks[].job_ids" in keys_tree(good)
