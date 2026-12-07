"""Tiện ích test: so cấu trúc khóa của phản hồi API với file mẫu trong backend/api-examples/."""
from __future__ import annotations

import json
from pathlib import Path

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "api-examples"


def load_file(name: str) -> dict:
    return json.loads((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))


def load_example(name: str):
    """Phần `response` của file mẫu."""
    return load_file(name)["response"]


def keys_tree(obj, prefix: str = "") -> set[str]:
    """Tập đường dẫn khóa đệ quy. List → xét phần tử đầu (ký hiệu []). Dict có khóa động
    (branches, pilot_by_risk, per_class) vẫn so như khóa thường."""
    paths: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else k
            paths.add(p)
            paths |= keys_tree(v, p)
    elif isinstance(obj, list) and obj:
        paths |= keys_tree(obj[0], f"{prefix}[]")
    return paths


def assert_matches_example(actual, name: str, ignore: set[str] = frozenset()) -> None:
    """Phản hồi thật phải có đúng các khóa như file mẫu (bỏ qua giá trị).
    `ignore`: tiền tố đường dẫn được phép khác (vd khóa động như 'per_class.')."""
    want = {p for p in keys_tree(load_example(name)) if not any(p.startswith(i) for i in ignore)}
    got = {p for p in keys_tree(actual) if not any(p.startswith(i) for i in ignore)}
    missing, extra = sorted(want - got), sorted(got - want)
    assert not missing and not extra, f"{name}: thiếu {missing}, thừa {extra}"
