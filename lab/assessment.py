"""Score user-supplied, aligned development returns under explicit rules."""

from . import robustness
from .discovery import _keys, _number, _text, stamp, utc_now
from .files import digest, encode
from .statistics import measure


FIELDS = ("objective", "benchmark", "candidates", "periods_per_year", "risk_free",
          "target", "metric", "direction", "checks", "robustness")
DIAGNOSTICS = {"excess_p05", "excess_p50", "excess_p95", "drawdown_p50",
               "drawdown_p95", "stressed_return", "cost_drag", "return_vs_panel_median",
               "pbo", "walk_forward_excess", "walk_forward_drawdown"}


def validate(config):
    _keys(config, FIELDS, "Analysis")
    _text(config["objective"], "objective")
    _text(config["metric"], "metric")
    if config["direction"] not in ("maximize", "minimize"):
        raise ValueError("direction must be maximize or minimize.")
    if not isinstance(config["candidates"], dict):
        raise ValueError("candidates must map IDs to aligned periodic returns.")
    if not isinstance(config["benchmark"], list):
        raise ValueError("benchmark must be an array of aligned periodic returns.")
    metrics = set(_measure(config, config["benchmark"]))
    if config["robustness"] is not None:
        robustness.validate_settings(config["robustness"], len(config["benchmark"]),
                                     len(config["candidates"]) or 2)
        metrics.update(DIAGNOSTICS)
    if config["metric"] in ("pbo", "walk_forward_excess", "walk_forward_drawdown"):
        raise ValueError("Panel-wide measures can gate the search but cannot rank candidates.")
    if config["metric"] not in metrics:
        raise ValueError("Unknown or disabled ranking metric.")
    if not isinstance(config["checks"], list) or not config["checks"]:
        raise ValueError("Define at least one acceptance check.")
    for rule in config["checks"]:
        _keys(rule, ("metric", "op", "limit"), "Acceptance check")
        _text(rule["metric"], "check metric")
        if rule["metric"] not in metrics or rule["op"] not in (">=", "<="):
            raise ValueError("Use a supported metric and >= or <= for each check.")
        _number(rule["limit"], "check limit")


def _measure(config, returns):
    return measure(returns, config["benchmark"], config["periods_per_year"],
                   config["risk_free"], config["target"])


def validate_panel(config):
    """Validate every fixed series before creating a durable search checkpoint."""
    if config["robustness"] is not None:
        robustness.validate_panel(config["candidates"], config["benchmark"], config["robustness"])
    else:
        for key, series in config["candidates"].items():
            _text(key, "candidate ID")
            if not isinstance(series, list):
                raise ValueError("Candidate values must be return arrays.")
            _measure(config, series)


def _check(rule, metrics):
    value = metrics[rule["metric"]]
    if value is None:
        status = "UNAVAILABLE"
    else:
        passed = value >= rule["limit"] if rule["op"] == ">=" else value <= rule["limit"]
        status = "PASS" if passed else "FAIL"
    return {**rule, "value": value, "status": status}


def _decision(checks, score):
    issues = []
    for check in checks:
        if check["status"] != "PASS":
            value = check["value"]
            actual = "unavailable" if value is None else str(value)
            if type(value) is float and float(f"{value:.6g}") != check["limit"]:
                actual = f"{value:.6g}"
            issues.append(f"{check['metric']} was {actual}, required {check['op']} {check['limit']}")
    if score is None:
        issues.append("Ranking metric unavailable")
    if score is None or any(c["status"] == "UNAVAILABLE" for c in checks):
        return "BLOCKED", ". ".join(issues) + "."
    if issues:
        return "FAIL", ". ".join(issues) + "."
    return "PASS", f"All {len(checks)} required checks passed."


def rank(rows, direction):
    """Rank by the registered metric, keeping unavailable scores last."""
    sign = -1 if direction == "maximize" else 1
    return sorted(rows, key=lambda r: (r["score"] is None, sign * (r["score"] or 0), r["id"]))


def assess(config, study_id):
    validate(config)
    panel = config["candidates"]
    if not panel:
        raise ValueError("Supply candidate return series.")
    measured = {}
    for key, series in panel.items():
        _text(key, "candidate ID")
        if not isinstance(series, list):
            raise ValueError("Candidate values must be return arrays.")
        measured[key] = _measure(config, series)
    diagnostics = None
    if config["robustness"] is not None:
        diagnostics = robustness.analyze(panel, config["benchmark"], config["robustness"])
        wf = diagnostics["walk_forward"]
        for key, metrics in measured.items():
            metrics.update(diagnostics["candidates"][key])
            metrics.update(pbo=diagnostics["pbo"]["probability"],
                           walk_forward_excess=wf["excess_return"],
                           walk_forward_drawdown=wf["max_drawdown"])
    rows = []
    for key, metrics in measured.items():
        checks = [_check(rule, metrics) for rule in config["checks"]]
        score = metrics[config["metric"]]
        status, reason = _decision(checks, score)
        rows.append({
            "id": key, "name": key, "status": status, "score": score, "reason": reason,
            "evidence": "Net return series SHA-256 " + digest(encode(panel[key])),
            "metrics": metrics, "returns": panel[key], "checks": checks,
        })
    passed = sum(r["status"] == "PASS" for r in rows)
    blocked = sum(r["status"] == "BLOCKED" for r in rows)
    return {
        "study_id": study_id, "generated_utc": stamp(utc_now()), "status": "COMPLETE",
        "objective": config["objective"], "metric": config["metric"],
        "direction": config["direction"], "completed": len(rows), "budget": len(rows),
        "reason": f"{passed} passed, {len(rows)-passed-blocked} failed, {blocked} blocked. "
                  "Development results require separate validation.",
        "candidates": rank(rows, config["direction"]), "benchmark": config["benchmark"],
        "robustness": diagnostics, "source_sha256": digest(encode(config)),
        "settings": {k: v for k, v in config.items() if k not in ("benchmark", "candidates")},
    }
