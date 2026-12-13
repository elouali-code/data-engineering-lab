from pathlib import Path

from dockerlint import lint
from dockerlint.__main__ import main

EX = Path(__file__).parent.parent / "examples"


def rules(text):
    return {f.rule for f in lint(text)}


def test_latest_and_untagged_flagged():
    assert "DL001" in rules("FROM python:latest")
    assert "DL001" in rules("FROM python")
    assert "DL001" not in rules("FROM python:3.12-slim")
    assert "DL001" not in rules("FROM scratch")
    assert "DL001" not in rules("FROM python@sha256:abc")


def test_registry_port_is_not_a_tag():
    assert "DL001" in rules("FROM localhost:5000/app")


def test_multistage_checks_last_stage_user():
    text = "FROM a:1 AS build\nUSER app\nFROM b:1\nCMD [\"x\"]"
    assert "DL002" in rules(text)
    assert "DL002" not in rules("FROM b:1\nUSER app")


def test_apt_rules():
    r = rules("FROM a:1\nRUN apt-get update && apt-get install curl")
    assert {"DL003", "DL004"} <= r
    ok = "FROM a:1\nRUN apt-get install -y curl && rm -rf /var/lib/apt/lists/*"
    assert not ({"DL003", "DL004"} & rules(ok))


def test_pip_add_cmd_rules():
    r = rules("FROM a:1\nADD . /app\nRUN pip install x\nCMD run.sh")
    assert {"DL005", "DL006", "DL009"} <= r
    assert "DL006" not in rules("FROM a:1\nADD https://x/y.tgz /y")


def test_cache_busting_copy_order():
    bad = "FROM a:1\nCOPY . .\nRUN pip install -r requirements.txt"
    good = "FROM a:1\nCOPY requirements.txt .\nRUN pip install -r requirements.txt\nCOPY . ."
    assert "DL008" in rules(bad)
    assert "DL008" not in rules(good)


def test_good_example_is_clean():
    assert lint((EX / "Dockerfile.good").read_text()) == []


def test_bad_example_triggers_many_rules():
    assert len(rules((EX / "Dockerfile.bad").read_text())) >= 7


def test_cli_exit_codes(capsys):
    assert main([str(EX / "Dockerfile.good")]) == 0
    assert main([str(EX / "Dockerfile.bad")]) == 1
    assert "DL001" in capsys.readouterr().out
