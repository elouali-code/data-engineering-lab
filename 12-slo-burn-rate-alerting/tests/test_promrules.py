from slo.alerting import DEFAULT_RULES
from slo.models import SLO
from slo.promrules import _dur, alert_expr, render_rules


def test_duration_formatting():
    assert [_dur(s) for s in (300, 3600, 259200, 90)] == ["5m", "1h", "3d", "90s"]


def test_availability_expression_has_both_windows_and_threshold():
    expr = alert_expr(SLO("availability", 0.999), DEFAULT_RULES[0])
    assert "[1h]" in expr and "[5m]" in expr and "\nand\n" in expr
    assert "14.4 * 0.001" in expr


def test_latency_expression_uses_histogram():
    expr = alert_expr(SLO("latency", 0.99, latency_threshold=0.3), DEFAULT_RULES[1])
    assert 'le="0.3"' in expr and "_count" in expr


def test_rendered_file_structure():
    text = render_rules(SLO("availability", 0.999), DEFAULT_RULES)
    assert text.startswith("groups:")
    assert text.count("- alert:") == 3
    assert "severity: ticket" in text and "severity: page" in text


def test_cli_prints_rules(capsys):
    from slo.cli import main
    assert main(["--prom-rules"]) == 0
    assert "groups:" in capsys.readouterr().out


def test_cli_runs_scenario(capsys):
    from slo.cli import main
    assert main(["--scenario", "blip"]) == 0
    assert "Alerts: none" in capsys.readouterr().out
