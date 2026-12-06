"""Hợp đồng H2: file mẫu api-examples/ phải khớp schema Pydantic mà API thật dùng."""
import pytest
from pydantic import TypeAdapter, ValidationError

from app.schemas import (
    BatchCreate, BatchDetail, BatchSummary, Compare, CvatUrl, Health, ImageDetail, ImagePage,
    InvalidImage, ManualTask, ModelOut, StatusOut, UploadOut,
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
}


@pytest.mark.parametrize("name,model", SCHEMA_OF.items())
def test_example_validates(name, model):
    TypeAdapter(model).validate_python(load_example(name))


def test_19_files_exist():
    names = sorted(p.stem for p in EXAMPLES_DIR.glob("*.json"))
    assert len(names) == 19 and names[0] == "00-error" and names[-1] == "18-models"


def test_every_file_has_method_path_request_response():
    for p in EXAMPLES_DIR.glob("*.json"):
        f = load_file(p.stem)
        assert {"method", "path", "request", "response"} <= set(f), p.name


def test_04_keys_exact():
    assert set(load_example("04-batch-detail")) == {
        "id", "name", "status", "split", "progress", "image_count", "invalid_count", "risk_counts",
        "sample_counts", "model_version", "qc_model", "error", "cvat_tasks", "created_at",
    }


def test_request_bodies_validate():
    BatchCreate(**load_file("02-batch-create")["request"])
    BatchCreate(**load_file("02-batch-create")["request_alt"])
    TypeAdapter(list[ManualTask]).validate_python(load_file("12-cvat-tasks")["request"])


def test_batch_create_requires_one_source():
    for bad in ({"name": "x"}, {"name": "x", "split": "experiment", "image_dir": "d"},
                {"name": "x", "split": "nope"}, {"name": "", "split": "experiment"}):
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
