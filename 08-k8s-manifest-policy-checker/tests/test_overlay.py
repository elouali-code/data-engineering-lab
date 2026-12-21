import copy

import pytest

from k8scheck.loader import load_path
from k8scheck.overlay import apply_patches, merge


def test_dicts_merge_recursively_without_mutation():
    base = {"a": {"x": 1, "y": 2}, "b": 1}
    snapshot = copy.deepcopy(base)
    assert merge(base, {"a": {"y": 3}}) == {"a": {"x": 1, "y": 3}, "b": 1}
    assert base == snapshot


def test_named_lists_merge_by_name_and_append():
    base = [{"name": "web", "image": "a:1"}, {"name": "side", "image": "s:1"}]
    out = merge(base, [{"name": "web", "image": "a:2"}, {"name": "new", "image": "n:1"}])
    assert [c["name"] for c in out] == ["web", "side", "new"]
    assert out[0]["image"] == "a:2" and out[1]["image"] == "s:1"


def test_plain_lists_are_replaced():
    assert merge({"args": ["a", "b"]}, {"args": ["c"]}) == {"args": ["c"]}


def test_patch_with_missing_target_raises():
    manifests = load_path(__import__("pathlib").Path("manifests/base"))
    with pytest.raises(ValueError, match="not found"):
        apply_patches(manifests, [{"kind": "Deployment", "name": "ghost", "patch": {}}])


def test_prod_overlay_changes_replicas_and_image_only():
    from pathlib import Path
    from k8scheck.overlay import load_patches
    base = load_path(Path("manifests/base"))
    out = apply_patches(base, load_patches(Path("manifests/overlays/prod")))
    dep = next(m for m in out if m["kind"] == "Deployment")
    c = dep["spec"]["template"]["spec"]["containers"][0]
    assert dep["spec"]["replicas"] == 3
    assert c["image"] == "nginx:1.27.3"
    assert c["resources"]["limits"]["cpu"] == "500m"
    assert c["resources"]["requests"]["cpu"] == "100m"  # untouched
    assert base[0]["spec"]["replicas"] == 1  # input intact
