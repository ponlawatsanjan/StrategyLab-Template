"""Development diagnostics for aligned, precomputed net return paths."""

from itertools import combinations
from math import expm1, fsum, isfinite, log1p
from random import Random


_INTEGERS = ("train", "test", "gap", "block", "simulations", "seed", "partitions")


def _finite(x):
    if type(x) not in (int, float):
        return False
    try:
        return isfinite(x)
    except OverflowError:
        return False


def validate_settings(settings, n, m=2):
    """Reject invalid windows and excessive work before preparing candidate returns."""
    if type(m) is not int or not 2 <= m <= 512:
        raise ValueError("Provide 2 to 512 predeclared variants for panel analysis.")
    if type(n) is not int or n <= 0:
        raise ValueError("The benchmark needs a positive integer sample length.")
    if not isinstance(settings, dict) or set(settings) != {*_INTEGERS, "cost_stress"}:
        raise ValueError("Provide train, test, gap, block, simulations, seed, partitions and cost_stress.")
    for key in _INTEGERS:
        minimum = 0 if key in ("gap", "seed") else 1
        if type(settings[key]) is not int or settings[key] < minimum:
            raise ValueError(f"{key} must be an integer of at least {minimum}.")
    cost = settings["cost_stress"]
    if not _finite(cost) or cost < 0:
        raise ValueError("cost_stress must be a finite nonnegative per-period cost.")
    train, test, gap = settings["train"], settings["test"], settings["gap"]
    folds = (n - train - gap) // test
    if folds < 1:
        raise ValueError("Allow at least one complete train, gap and test window.")
    if settings["block"] >= n:
        raise ValueError("Use a block length shorter than the sample.")
    k = settings["partitions"]
    if k % 2 or k > 12 or n % k:
        raise ValueError("partitions must be an even divisor of the sample length from 2 to 12.")
    draws = settings["simulations"]
    if (n > 100_000 or m * n > 1_000_000 or folds > 10_000 or folds * train * m > 20_000_000
            or draws > 100_000 or draws * m > 1_000_000 or draws * n * m > 30_000_000):
        raise ValueError("Panel exceeds the offline work limits in docs/ROBUSTNESS_ENGINE.md.")


def validate_panel(panel, benchmark, settings):
    if not isinstance(panel, dict) or not isinstance(benchmark, list):
        raise ValueError("Provide a variant mapping and an aligned benchmark list.")
    n = len(benchmark)
    validate_settings(settings, n, len(panel))
    if any(not isinstance(k, str) or not k.strip() for k in panel):
        raise ValueError("Each variant needs a nonblank string ID.")
    for series in (benchmark, *panel.values()):
        if not isinstance(series, list) or len(series) != n:
            raise ValueError("All variants need lists aligned to the full benchmark.")
        if any(not _finite(x) or x <= -1 for x in series):
            raise ValueError("Returns must be finite numbers greater than -1.")
    if any(x - settings["cost_stress"] <= -1 for series in panel.values() for x in series):
        raise ValueError("A cost-stressed return would be at or below -1.")


def _compound(logs):
    try:
        return expm1(fsum(logs))
    except OverflowError as exc:
        raise ValueError("Compounded return exceeds the finite numeric range.") from exc


def _drawdown(logs):
    # The initial equity is a peak too. Accumulate log losses since the latest peak.
    underwater = worst = 0.0
    for change in logs:
        underwater = min(0.0, underwater + change)
        worst = min(worst, underwater)
    return abs(expm1(worst))


def _walk_forward(paths, reference, train, test, gap):
    windows, held = [], []
    first = train + gap
    for start in range(first, len(reference) - test + 1, test):
        left, right = start - first, start - gap
        scores = {key: fsum(path[left:right]) for key, path in paths.items()}
        # Paths are sorted by ID before selection, including in tied windows.
        selected = max(scores, key=scores.get)
        end = start + test
        sample = paths[selected][start:end]
        held.extend(sample)
        windows.append({
            "train_start": left, "train_end": right, "test_start": start, "test_end": end,
            "selected": selected, "train_return": _compound([scores[selected]]),
            "test_return": _compound(sample), "benchmark_return": _compound(reference[start:end]),
        })
    stop = first + len(held)
    total, matched = _compound(held), _compound(reference[first:stop])
    return {
        "windows": windows, "observations": len(held), "unused_tail": len(reference) - stop,
        "total_return": total, "benchmark_return": matched, "excess_return": total - matched,
        "max_drawdown": _drawdown(held),
    }


def _pbo(paths, partitions):
    """Rank the training winner in every complementary half of the panel."""
    size = len(next(iter(paths.values()))) // partitions
    groups = range(partitions)
    sums = {key: [fsum(path[i * size:(i + 1) * size]) for i in groups]
            for key, path in paths.items()}
    splits = below = at_median = tied_train = flat_test = 0
    for train in combinations(groups, partitions // 2):
        test = [i for i in groups if i not in train]
        ins = {key: fsum(row[i] for i in train) for key, row in sums.items()}
        out = {key: fsum(row[i] for i in test) for key, row in sums.items()}
        winner = max(ins, key=ins.get)
        selected = out[winner]
        # Twice the ascending midrank, with rank 1 assigned to the worst value.
        rank2 = 1 + sum((score < selected) + (score <= selected) for score in out.values())
        below += rank2 < len(out) + 1
        at_median += rank2 == len(out) + 1
        tied_train += sum(score == ins[winner] for score in ins.values()) > 1
        flat_test += len(set(out.values())) == 1
        splits += 1
    return {
        "probability": below / splits if flat_test < splits else None,
        "splits": splits, "below_median": below, "at_median": at_median,
        "tied_train": tied_train, "flat_test": flat_test,
    }


def _percentile(ordered, percent):
    low, remainder = divmod((len(ordered) - 1) * percent, 100)
    if not remainder:
        return ordered[low]
    return ordered[low] * (1 - remainder / 100) + ordered[low + 1] * (remainder / 100)


def _bootstrap(paths, reference, block, simulations, seed):
    rng = Random(seed)
    n = len(reference)
    samples = {key: ([], []) for key in paths}
    for _ in range(simulations):
        indices = []
        while len(indices) < n:
            start = rng.randrange(n)
            indices.extend((start + j) % n for j in range(min(block, n - len(indices))))
        matched = _compound(reference[i] for i in indices)
        for key, path in paths.items():
            drawn = [path[i] for i in indices]
            excess, drawdown = samples[key]
            excess.append(_compound(drawn) - matched)
            drawdown.append(_drawdown(drawn))
    result = {}
    for key, (excess, drawdown) in samples.items():
        excess.sort()
        drawdown.sort()
        result[key] = {
            "excess_p05": _percentile(excess, 5),
            "excess_p50": _percentile(excess, 50),
            "excess_p95": _percentile(excess, 95),
            "drawdown_p50": _percentile(drawdown, 50),
            "drawdown_p95": _percentile(drawdown, 95),
        }
    return result


def analyze(panel, benchmark, settings):
    """Compute diagnostics without accessing any study, account or external data."""
    validate_panel(panel, benchmark, settings)
    paths = {key: list(map(log1p, panel[key])) for key in sorted(panel)}
    reference = list(map(log1p, benchmark))
    matched = _compound(reference)
    totals = {key: _compound(path) for key, path in paths.items()}
    ordered = sorted(totals.values())
    center = _percentile(ordered, 50)
    sensitivity = {
        "min_return": ordered[0], "median_return": center, "max_return": ordered[-1],
        "return_range": ordered[-1] - ordered[0],
        "fraction_above_benchmark": sum(r > matched for r in ordered) / len(ordered),
    }
    walk = _walk_forward(paths, reference, settings["train"], settings["test"], settings["gap"])
    pbo = _pbo(paths, settings["partitions"])
    candidates = _bootstrap(paths, reference, settings["block"], settings["simulations"],
                            settings["seed"])
    for key, metrics in candidates.items():
        stressed = _compound(log1p(x - settings["cost_stress"]) for x in panel[key])
        metrics.update(stressed_return=stressed, cost_drag=totals[key] - stressed,
                       return_vs_panel_median=totals[key] - center)
    return {"walk_forward": walk, "pbo": pbo, "sensitivity": sensitivity, "candidates": candidates}
