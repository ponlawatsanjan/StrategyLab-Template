# Measure performance from paired returns

Use [`measure`](../lab/statistics.py) once you have **net simple returns** from a study. Supply decimal changes for equally spaced periods in chronological order. A 1% gain is `0.01`. The benchmark must cover the same dates in the same order. Check timestamps, trading costs, cash flows and missing observations before calling the engine. Arrays of numbers alone cannot establish alignment.

## Check one calculation

Run this synthetic example in Python from the repository root. It writes no files to your study.

```python
from lab.statistics import measure

metrics = measure(
    returns=[0.10, -0.20, 0.25],
    benchmark=[0.10, 0.00, 0.10],
    periods_per_year=12,
    risk_free=0.01,
    target=0.02,
)
print(metrics)
```

The candidate grows from 100 to 110, drops to 88 and returns to 110. The benchmark ends at 121. The candidate gains 10%, trails the benchmark by 11 percentage points and has a maximum drawdown of 20%. The [tests](../tests/test_statistics.py) check all 22 measures plus the observation count against hand calculations. Three observations illustrate arithmetic only.

## Set the units

Both return arrays must have the same positive length. Every return, `risk_free` and `target` must be finite and greater than −1. The engine assumes equity stays positive. Report a total loss or insolvency separately and stop the evaluation. Never discard the failed period.

Use the study's positive integer `periods_per_year` for **P**. Both reference rates apply to a **single period**. For an effective annual rate **a**, the equivalent constant periodic rate is `(1 + a) ** (1 / P) - 1`. Specify these choices before comparing candidates.

## Read the output

| Field | Calculation and units |
| --- | --- |
| `observations` | Number of paired periods, **n** |
| `total_return`, `benchmark_return` | For each series separately, multiply all `1 + return` factors and subtract one |
| `excess_return` | Candidate total return minus benchmark total return, in decimal points |
| `annualized_return` | Geometric growth `(1 + total_return) ** (P / n) - 1` |
| `mean_return`, `worst_return`, `best_return` | Arithmetic mean, minimum and maximum candidate return per period |
| `positive_fraction` | Fraction of candidate periods with a strictly positive return |
| `volatility` | Sample standard deviation using divisor **n − 1**, scaled by √P |
| `sharpe` | Mean periodic return above the risk-free rate, divided by periodic sample standard deviation, scaled by √P |
| `downside_deviation` | Root mean square of `min(return - target, 0)` across **all n periods**, scaled by √P |
| `sortino` | Mean return minus target, multiplied by P and divided by annualized downside deviation |
| `tracking_error`, `information_ratio` | For paired candidate minus benchmark returns, compute annualized sample volatility and the annualized mean-to-volatility ratio using the same arithmetic scaling as Sharpe |
| `max_drawdown`, `calmar` | Largest decline from a running wealth peak, expressed as a positive fraction. Calmar divides annualized geometric growth by this decline over the full sample |
| `drawdown_peak`, `drawdown_trough`, `drawdown_recovery` | Positions of the peak before the deepest loss, its trough and the first subsequent mark reaching that peak. Opening wealth has index 0. The first return ends at index 1 |
| `longest_underwater` | Largest count of consecutive marks below their previous high, including an unfinished decline |
| `var_95`, `expected_shortfall_95` | Historical one-period loss threshold and mean loss in the worst 5% of returns. A loss is positive and a gain is negative |

For the historical tail, sort returns from lowest to highest. The cutoff is the return at one-based rank `ceil(n / 20)`. Weight exactly `n / 20` observations for the tail mean, using a fractional last observation when necessary. Negate the cutoff and the mean to report losses. With 20 observations or fewer, both values use just the worst return.

## Know what remains uncertain

The engine returns `None` (JSON `null`) for unavailable values, including ratios with zero denominators, sample deviations with one observation, absent drawdown dates and an unrecovered peak's recovery date. Handle a missing required metric as unresolved under the [robustness rules](ROBUSTNESS.md). A constant positive series has no defined Sharpe ratio. A sample with no drawdown has no defined Calmar ratio.

Compounding uses logarithms for numerical stability. Overflow in annualized growth leaves growth and Calmar unavailable. Other out-of-range calculations can raise `ValueError`. Record units, numerical tolerances and minimum sample requirements with the scorecard. Exposure, turnover, trade counts and execution quality require position or event data beyond the paired returns.

Annualization is a reporting convention. Serial dependence can distort square-root scaling. A short observation window can produce extremely large annualized growth. Inspect the raw returns, compare time windows and retain the underlying evidence. See [William Sharpe on time dependence](https://web.stanford.edu/~wfsharpe/art/sr/SR.htm) and the [PerformanceAnalytics reference on downside deviation, Calmar and historical tail measures](https://cran.rstudio.org/web/packages/PerformanceAnalytics/refman/PerformanceAnalytics.html).
