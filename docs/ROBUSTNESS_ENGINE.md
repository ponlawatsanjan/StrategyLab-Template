# Test a panel of development returns

Use these diagnostics to ask how sensitive a result is to the development period, near-neighbor settings, costs and candidate selection. Choose the panel and [assessment rules](ROBUSTNESS.md) before measuring performance. Keep the reserved final evaluation separate.

## Prepare the inputs

Call `lab.robustness.analyze(panel, benchmark, settings)` with three private inputs. The function reads no files and returns a JSON-compatible dictionary.

- `panel` maps each candidate's unique, nonblank string ID to a list of periodic net simple returns. Include every comparable trial for a selection audit. Document any missing series.
- `benchmark` is a list of returns for exactly the same periods. Arrange every list chronologically from oldest to newest. A decimal of 0.01 means 1%. All returns must be finite and greater than −1. Check timestamps, comparable funding, costs and availability upstream. Equal lengths alone cannot verify alignment.
- `settings` has the eight required entries below. All counts are in observations. There are no assumed instruments, parameters or pass levels.

| Entry | How to choose it |
| --- | --- |
| `train` | Positive integer length of the selection window. |
| `test` | Positive integer length of each later evaluation window, also the stride. |
| `gap` | Nonnegative integer count between selection and evaluation. Allow for label overlap and information delays. At least one full train, gap and test cycle must fit. |
| `block` | Positive integer bootstrap block length below the sample length. Compare plausible lengths for the dependence in your series. |
| `simulations` | Positive integer replication count. Check how much the percentiles change across seeds and counts. One draw is useful only for debugging. |
| `seed` | Nonnegative integer for the local pseudorandom generator. Keep it and the interpreter version with your evidence. |
| `partitions` | Even integer from 2 through 12 dividing the full sample length exactly. |
| `cost_stress` | Nonnegative decimal cost subtracted each period. Every stressed return must remain above −1. |

## Read the diagnostics

### Walk-forward selection

The engine ranks precomputed variants by compounded training return. After the gap it takes the winning variant's returns for the next test window. It rolls both windows forward by `test` and repeats. Exact training ties select the lexicographically first ID. This is a fixed-width application of [rolling-origin evaluation](https://otexts.com/fpp3/toolbox.html) as described in section 5.10.

Inspect `walk_forward.windows` for the selection and returns at each step. Positions start at zero and end indices are exclusive. The engine joins consecutive test returns and reports total return, matched benchmark return, their difference, positive maximum drawdown and observation count. Drawdowns carry across window boundaries starting with initial wealth as a peak. `unused_tail` counts any final incomplete test periods.

This estimates a selection rule over existing paths. Train any underlying models with only the information available at each decision. The engine cannot refit models, recreate position transfers, charge switching costs or remove future information from supplied series. Check those effects in a separate simulation where relevant.

### Paired Monte Carlo

Each replication samples random starting positions with replacement. It appends contiguous blocks, wrapping from the final observation to the first, until it has the original sample length. Every variant and the benchmark use the same sampled positions. This implements the [circular block bootstrap of Politis and Romano](https://statistics.stanford.edu/technical-reports/circular-block-resampling-procedure-stationary-data).

For each variant, `excess_p05`, `excess_p50` and `excess_p95` describe the 5th, 50th and 95th percentiles of the difference in compounded returns against the benchmark. `drawdown_p50` and `drawdown_p95` describe peak-to-trough loss magnitudes. Percentiles interpolate linearly between sorted replications at position `(count - 1) × percentile / 100`.

These are empirical resampling summaries conditional on the history. They assume blocks are representative across time. Changes in regime, dependence beyond the block length or very short samples can make those summaries misleading. They confer no guarantee or selection adjustment.

### Sensitivity

Compare each candidate's compounded `stressed_return` and `cost_drag` (original minus stressed return) with its ordinary result. A constant extra cost approximates uniform drag. Test turnover, fill rates and latency in your execution model.

For parameter sensitivity, supply variants from a predeclared neighborhood, changing one parameter at a time. `sensitivity` reports the lowest, median and highest compounded returns, their range and the fraction strictly beating the benchmark. `return_vs_panel_median` measures each candidate's difference from the median. Record which parameters vary. If candidates represent unrelated ideas, the same numbers describe cross-candidate dispersion only.

### Probability of backtest overfitting

Following [Bailey, Borwein, López de Prado and Zhu](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf), the engine partitions the observations into equal contiguous blocks and examines **every** choice of half the blocks for training. Four blocks give six splits. It ranks variants by summed log growth, equivalent to ordering by compounded return, with the same training tie rule as walk-forward. It ranks each training winner again on the complementary blocks. Held-out ties share the mean of the ranks they occupy.

`pbo.probability` is the fraction of splits where the winner ranks **strictly below** the held-out median rank. A rank exactly at the median stays in the denominator. Inspect `at_median`, `tied_train` and `flat_test` counts for possible tie effects. When all splits have flat held-out rankings, probability is `null` because there is no distinguishable ranking.

This measures rank reversal for the supplied panel and compounded-return selection criterion. The splits overlap and can mix earlier and later dates. A low value cannot establish profitability or validate a different ranking rule. Review omitted trials and disclose all prior exposure.

## Work limits and verification

The engine accepts 2–512 variants, up to 100,000 observations, 10,000 complete test windows and 100,000 simulations. It rejects workloads above any of the following limits before sampling.

| Work | Limit |
| --- | ---: |
| Observations × variants | 1,000,000 |
| Windows × training length × variants | 20,000,000 |
| Simulations × variants | 1,000,000 |
| Simulations × observations × variants | 30,000,000 |

Use `validate_settings(settings, n, m)` with observation count `n` and candidate count `m` to check limits in advance. Run `python -B -m unittest tests.test_robustness -v` for hand-checked cases covering gaps, ties, paired sampling, rejected inputs and ranking reversals.
