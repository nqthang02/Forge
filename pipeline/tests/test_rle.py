import numpy as np

from m26pipeline.utils.rle import mask_to_rle_string, rle_area, rle_string_to_mask


def test_roundtrip_random_mask():
    rng = np.random.default_rng(0)
    mask = rng.random((37, 53)) > 0.6
    s = mask_to_rle_string(mask)
    back = rle_string_to_mask([37, 53], s)
    assert np.array_equal(mask, back)
    assert rle_area(s) == int(mask.sum())


def test_mask_starting_with_one_and_empty_mask():
    mask = np.zeros((4, 5), dtype=bool)
    mask[0, 0] = True
    assert np.array_equal(rle_string_to_mask([4, 5], mask_to_rle_string(mask)), mask)

    empty = np.zeros((4, 5), dtype=bool)
    assert rle_area(mask_to_rle_string(empty)) == 0


def test_known_pycocotools_string():
    # Mask 3x3, chỉ pixel giữa = 1 → counts [4, 1, 4] → chuỗi "414" theo pycocotools
    mask = np.zeros((3, 3), dtype=bool)
    mask[1, 1] = True
    assert mask_to_rle_string(mask) == "414"
