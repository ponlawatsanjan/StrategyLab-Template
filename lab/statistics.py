"""Descriptive performance measures on paired, equally spaced net simple returns."""

from decimal import Decimal
from math import expm1, fsum, hypot, isfinite, log1p, sqrt, ulp


def _rate(value, name):
    try:
        if type(value) in (float, int) and value > -1 and isfinite(value):
            return float(value)
    except OverflowError:
        pass
    raise ValueError(f"{name} must be a finite numeric rate greater than -1.")


def _sample_sd(values):
    if len(values) < 2:
        return None
    # Center on a sample point first to retain the spread of nearly equal values.
    offsets = [v - values[0] for v in values]
    mean = fsum(offsets) / len(values)
    return hypot(*(d - mean for d in offsets)) / sqrt(len(values) - 1)


def _ratio(numerator, denominator, scale=1):
    if numerator is None or not denominator:
        return None
    value = numerator / denominator * scale
    return value if isfinite(value) else None


def _drawdowns(logs):
    """Track the deepest episode, counting from the opening mark at index zero."""
    peak = longest = 0
    worst_peak = trough = recovery = None
    below_peak = worst = 0.0
    for i, change in enumerate(logs, 1):
        # Allow roundoff when a rebound exactly cancels the previous loss.
        if below_peak + change >= -2 * ulp(below_peak) and change >= 0:
            peak = i
            below_peak = 0.0
            if trough is not None and recovery is None:
                recovery = i
        else:
            below_peak += change
            longest = max(longest, i - peak)
            if below_peak < worst:
                worst, worst_peak, trough, recovery = below_peak, peak, i, None
    return {
        "max_drawdown": abs(expm1(worst)),
        "drawdown_peak": worst_peak,
        "drawdown_trough": trough,
        "drawdown_recovery": recovery,
        "longest_underwater": longest,
    }


def _tail(returns):
    """Historical losses in the worst 5%, weighting a partial observation."""
    ranked = sorted(returns)
    whole, remainder = divmod(len(ranked), 20)
    cutoff = ranked[whole if remainder else whole - 1]
    mean = (fsum(ranked[:whole]) + remainder / 20 * cutoff) / (len(ranked) / 20)
    return -cutoff, -mean


def measure(returns, benchmark, periods_per_year, risk_free, target):
    """Measure paired returns. Both reference rates apply to a single period.

    All rates are decimals. Undefined metrics are None. See docs/STATISTICS.md.
    """
    if not all(isinstance(s, (list, tuple)) and s for s in (returns, benchmark)):
        raise ValueError("Supply two nonempty arrays of returns.")
    n = len(returns)
    if len(benchmark) != n:
        raise ValueError("Returns and benchmark must cover the same periods.")
    if type(periods_per_year) is not int or periods_per_year < 1:
        raise ValueError("periods_per_year must be a positive integer.")
    r = [_rate(x, "returns") for x in returns]
    b = [_rate(x, "benchmark") for x in benchmark]
    rf, hurdle = _rate(risk_free, "risk_free"), _rate(target, "target")
    try:
        logs = [log1p(x) for x in r]
        growth = fsum(logs)
        total = expm1(growth)
        reference = expm1(fsum(log1p(x) for x in b))
        annual_scale = sqrt(periods_per_year)
        sd = _sample_sd(r)
        # Constant decimal spreads can acquire spurious tracking error if
        # subtracted in binary, producing a huge, meaningless information ratio.
        active = [float(Decimal(str(x)) - Decimal(str(y))) for x, y in zip(r, b)]
        tracking = _sample_sd(active)
        downside = hypot(*(min(x - hurdle, 0.0) for x in r)) / sqrt(n)
        var, shortfall = _tail(r)
        result = _drawdowns(logs)
        try:
            annual = expm1(growth * (periods_per_year / n))
        except OverflowError:
            annual = None
        result.update(
            observations=n,
            total_return=total,
            benchmark_return=reference,
            excess_return=total - reference,
            annualized_return=annual,
            mean_return=fsum(r) / n,
            positive_fraction=sum(x > 0 for x in r) / n,
            best_return=max(r),
            worst_return=min(r),
            volatility=sd * annual_scale if sd is not None else None,
            tracking_error=tracking * annual_scale if tracking is not None else None,
            downside_deviation=downside * annual_scale,
            sharpe=_ratio(fsum(x - rf for x in r) / n, sd, annual_scale),
            sortino=_ratio(fsum(x - hurdle for x in r) / n, downside, annual_scale),
            information_ratio=_ratio(fsum(active) / n, tracking, annual_scale),
            calmar=_ratio(annual, result["max_drawdown"]),
            var_95=var,
            expected_shortfall_95=shortfall,
        )
    except OverflowError as exc:
        raise ValueError("Return statistics exceed numeric range.") from exc
    if any(v is not None and not isfinite(v) for v in result.values()):
        raise ValueError("Return statistics exceed numeric range.")
    return result
