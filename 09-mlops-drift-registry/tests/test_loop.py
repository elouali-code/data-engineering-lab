from mlops.data import generate
from mlops.loop import run
from mlops.monitor import monitor
from mlops.registry import ModelRegistry
from mlops.training import evaluate, train


def test_generator_is_deterministic():
    assert (generate(100, 5).X == generate(100, 5).X).all()


def test_concept_drift_hurts_a_static_model():
    model = train(generate(4000, 0), 0)
    assert evaluate(model, generate(3000, 1))["auc"] > 0.65
    assert evaluate(model, generate(3000, 2, concept_shift=1.0))["auc"] < 0.5


def test_monitor_stable_vs_concept_drift():
    train_set = generate(4000, 0)
    model = train(train_set, 0)
    base = evaluate(model, generate(2000, 1))["auc"]
    assert not monitor(model, train_set.X, generate(2000, 2), base).retrain
    res = monitor(model, train_set.X, generate(2000, 3, 0.7, 1.0), base)
    assert res.retrain and res.performance_drop


def test_full_loop_promotes_only_when_it_helps(tmp_path):
    logs = run(tmp_path / "reg", seed=0)
    assert [l.action for l in logs[:3]] == ["none"] * 3          # stable traffic: do nothing
    assert logs[5].action == "promoted"                          # concept drift: new champion
    assert logs[-1].production_version > 1
    assert logs[-1].auc_champion > 0.6                           # recovered
    reg = ModelRegistry(tmp_path / "reg")
    assert sum(m["stage"] == "production" for m in reg.list_versions()) == 1
