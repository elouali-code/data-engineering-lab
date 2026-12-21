import copy
from pathlib import Path

import pytest

from k8scheck.engine import check, exit_code
from k8scheck.loader import load_path
from k8scheck.rules import Context, image_tag

BASE = load_path(Path("manifests/base"))


def good():
    return copy.deepcopy(BASE)


def ids(findings):
    return {f.rule for f in findings}


def container(ms):
    return ms[0]["spec"]["template"]["spec"]["containers"][0]


@pytest.mark.parametrize("image,tag", [
    ("nginx", None), ("nginx:1.2", "1.2"), ("reg:5000/app", None),
    ("reg:5000/app:v1", "v1"), ("app@sha256:abc", "@sha256:abc"),
])
def test_image_tag_parsing(image, tag):
    assert image_tag(image) == tag


def test_clean_manifests_have_no_findings():
    assert check(good(), Context(env="prod", min_prod_replicas=1)) == []


@pytest.mark.parametrize("image", ["nginx", "nginx:latest"])
def test_unpinned_image(image):
    ms = good()
    container(ms)["image"] = image
    assert "K001-image-tag-pinned" in ids(check(ms))


def test_digest_pin_is_accepted():
    ms = good()
    container(ms)["image"] = "nginx@sha256:" + "a" * 64
    assert "K001-image-tag-pinned" not in ids(check(ms))


def test_missing_limits():
    ms = good()
    del container(ms)["resources"]["limits"]
    assert "K002-resource-limits" in ids(check(ms))


def test_privileged_and_host_network():
    ms = good()
    container(ms)["securityContext"]["privileged"] = True
    ms[0]["spec"]["template"]["spec"]["hostNetwork"] = True
    assert len([f for f in check(ms) if f.rule == "K003-no-privileged"]) == 2


def test_container_level_run_as_non_root_overrides_pod_level():
    ms = good()
    container(ms)["securityContext"]["runAsNonRoot"] = False
    assert "K004-run-as-non-root" in ids(check(ms))


def test_missing_probe_is_only_a_warning():
    ms = good()
    del container(ms)["livenessProbe"]
    findings = check(ms)
    assert [f.severity for f in findings] == ["warning"]
    assert exit_code(findings) == 0
    assert exit_code(findings, strict=True) == 1


def test_replicas_rule_only_applies_in_prod():
    assert "K006-prod-replicas" not in ids(check(good(), Context(env="dev")))
    assert "K006-prod-replicas" in ids(check(good(), Context(env="prod")))


def test_service_selector_mismatch():
    ms = good()
    ms[1]["spec"]["selector"] = {"app": "other"}
    assert "K007-service-selector" in ids(check(ms))


def test_service_target_port_not_exposed():
    ms = good()
    ms[1]["spec"]["ports"][0]["targetPort"] = 9999
    assert "K008-service-target-port" in ids(check(ms))


def test_named_target_port_is_not_flagged():
    ms = good()
    ms[1]["spec"]["ports"][0]["targetPort"] = "http"
    assert "K008-service-target-port" not in ids(check(ms))


def test_deployment_selector_must_match_template():
    ms = good()
    ms[0]["spec"]["selector"]["matchLabels"] = {"app": "nope"}
    assert "K009-deployment-selector" in ids(check(ms))


def test_disabled_rule_is_skipped():
    ms = good()
    container(ms)["image"] = "nginx"
    assert "K001-image-tag-pinned" not in ids(check(ms, disabled={"K001-image-tag-pinned"}))
