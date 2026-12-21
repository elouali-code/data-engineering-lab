import pytest

from mlops.registry import ModelRegistry, RegistryError


def make(tmp_path):
    return ModelRegistry(tmp_path / "reg")


def test_register_assigns_incrementing_versions(tmp_path):
    reg = make(tmp_path)
    assert reg.register({"m": 1}, {"auc": 0.7}) == 1
    assert reg.register({"m": 2}, {"auc": 0.8}) == 2
    assert reg.load(2) == {"m": 2}
    assert reg.meta(1)["stage"] == "none"


def test_promote_requires_staging(tmp_path):
    reg = make(tmp_path)
    v = reg.register("m", {})
    with pytest.raises(RegistryError):
        reg.promote(v)


def test_single_production_and_archive(tmp_path):
    reg = make(tmp_path)
    a, b = reg.register("a", {}), reg.register("b", {})
    for v in (a, b):
        reg.to_staging(v)
        reg.promote(v)
    assert reg.production_version == b
    assert reg.meta(a)["stage"] == "archived"
    assert [m["stage"] for m in reg.list_versions()].count("production") == 1


def test_rollback(tmp_path):
    reg = make(tmp_path)
    a, b = reg.register("a", {}), reg.register("b", {})
    for v in (a, b):
        reg.to_staging(v)
        reg.promote(v)
    assert reg.rollback() == a
    assert reg.production_version == a
    assert reg.meta(b)["stage"] == "archived"


def test_rollback_without_history_fails(tmp_path):
    reg = make(tmp_path)
    v = reg.register("a", {})
    reg.to_staging(v)
    reg.promote(v)
    with pytest.raises(RegistryError):
        reg.rollback()


def test_state_survives_reopen(tmp_path):
    reg = make(tmp_path)
    v = reg.register("a", {"auc": 0.9})
    reg.to_staging(v)
    reg.promote(v)
    again = ModelRegistry(tmp_path / "reg")
    assert again.production_version == v and again.load_production() == "a"
