import json

import pytest

from k8scheck.cli import main


def test_prod_overlay_passes(capsys):
    rc = main(["manifests/base", "--overlay", "manifests/overlays/prod", "--env", "prod"])
    assert rc == 0
    assert "OK" in capsys.readouterr().out


def test_base_alone_fails_prod_replica_policy(capsys):
    assert main(["manifests/base", "--env", "prod"]) == 1
    assert "K006" in capsys.readouterr().out


def test_bad_manifests_json_output(capsys):
    assert main(["manifests/bad", "--format", "json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert {"K001-image-tag-pinned", "K003-no-privileged", "K007-service-selector"} <= {
        d["rule"] for d in data
    }


def test_unknown_rule_id_is_usage_error():
    assert main(["manifests/base", "--disable", "K999"]) == 2


def test_missing_path_or_bad_overlay_target(tmp_path, capsys):
    patch = tmp_path / "p.yaml"
    patch.write_text("- {kind: Deployment, name: ghost, patch: {}}\n")
    assert main(["manifests/base", "--overlay", str(patch)]) == 2
    assert "not found" in capsys.readouterr().err


def test_document_without_kind_is_rejected(tmp_path):
    f = tmp_path / "x.yaml"
    f.write_text("foo: bar\n")
    assert main([str(f)]) == 2
