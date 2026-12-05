import numpy as np
from PIL import Image

from m26pipeline import validate_images


def _sharp_image(path, size=(1280, 720)):
    rng = np.random.default_rng(1)
    arr = (rng.random((size[1], size[0], 3)) * 255).astype(np.uint8)
    Image.fromarray(arr).save(path)


def test_validate_images_reasons(tmp_path):
    ok = tmp_path / "ok.jpg"
    _sharp_image(ok)

    small = tmp_path / "small.jpg"
    _sharp_image(small, size=(320, 180))

    blurry = tmp_path / "blurry.jpg"
    Image.new("RGB", (1280, 720), (120, 120, 120)).save(blurry)

    corrupt = tmp_path / "corrupt.jpg"
    corrupt.write_bytes(b"not an image")

    gif = tmp_path / "anim.gif"
    Image.new("RGB", (1280, 720), (0, 0, 0)).save(gif)

    missing = tmp_path / "missing.jpg"

    paths = [str(p) for p in (ok, small, blurry, corrupt, gif, missing)]
    res = validate_images(paths)

    assert res.valid == [str(ok)]
    reasons = {item["path"]: item["reason"] for item in res.invalid}
    assert reasons == {
        str(small): "wrong_size",
        str(blurry): "blurry",
        str(corrupt): "corrupt",
        str(gif): "wrong_format",
        str(missing): "not_found",
    }


def test_test_leak(tmp_path):
    from PIL import Image

    good = tmp_path / "gold1.jpg"
    Image.effect_noise((1280, 720), 64).convert("RGB").save(good)
    res = validate_images([str(good)], forbidden_names={"gold1.jpg"})
    assert res.valid == [] and res.invalid == [{"path": str(good), "reason": "test_leak"}]
    assert validate_images([str(good)]).valid == [str(good)]
