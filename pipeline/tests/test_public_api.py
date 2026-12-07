"""Bảo đảm API công khai đủ 11 hàm như đã hứa với Backend."""
import m26pipeline

EXPECTED = [
    "validate_images", "detect", "qc_boxes", "segment", "qc_masks", "to_coco",
    "render_overlay", "compute_miou", "parse_cvat_logs", "finetune", "evaluate_gold", "compare_ai_final",
]


def test_public_functions_exist():
    for name in EXPECTED:
        assert callable(getattr(m26pipeline, name)), name


def test_classes_match_bdd100k():
    assert m26pipeline.CLASSES == [
        "pedestrian", "rider", "car", "truck", "bus", "train", "motorcycle", "bicycle",
    ]


def test_contract_1_2_0():
    from m26pipeline.types import INVALID_REASONS, ImageQC, MaskResult

    assert m26pipeline.CONTRACT_VERSION == "1.2.0"
    assert "test_leak" in INVALID_REASONS
    assert {"p_wrong", "score", "flag", "source"} <= MaskResult.__dataclass_fields__.keys()
    assert {"in_review_sample", "qc_mode", "night"} <= ImageQC.__dataclass_fields__.keys()


def test_load_config_has_all_thresholds():
    cfg = m26pipeline.load_config()
    assert {"red_below", "green_from", "sample_yellow", "sample_green"} <= cfg["qc_masks"].keys()
    assert cfg["metrics"]["idle_gap_s"] == 60
