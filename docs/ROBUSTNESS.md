# Which robustness checks should I run?

Before looking at results, decide what could disqualify a candidate. Record those checks in a copy of the [blank scorecard](../templates/validation/scorecard.md). Use [the 14 research questions](../templates/validation/coverage.md) to check for omissions.

For aligned net returns, [run the research commands](ANALYSIS.md) to calculate [performance measures](STATISTICS.md) and [panel diagnostics](ROBUSTNESS_ENGINE.md). For other outputs, supply a suitable evaluator. For example, a forecast can be tested for prediction error before any portfolio or fill model exists. Its return, drawdown and trading costs are unknown at that point. The discovery queue checks the stage order, reviewer verdict and one numeric score. It cannot establish statistical validity on its own.

## 1. Choose a minimum test plan

| Study | Start with | Add when relevant |
| --- | --- | --- |
| Any prediction or strategy | Data provenance, availability cutoffs, missing observations, a matched reference, chronological splits, prior exposure and failed trials | For refitting, use rolling or expanding training windows. Remove training labels that use the evaluation period. Record overlaps and gaps. |
| Signal or ranking | Forecast error or ranking quality against a simple comparator, with uncertainty by period | Calibration, changes in eligible instruments and subgroup performance. Avoid portfolio claims until execution and accounting exist. |
| Portfolio or trading rule | After-cost returns against a funded benchmark, volatility, maximum drawdown, time underwater, exposure, turnover and reconciliation | Risk-adjusted ratios, downside tails, residual positions, capital constraints and sensitivity to valuation. |
| Execution-dependent rule | Fees, slippage, latency, missed and partial fills, rejects, stale inputs, outages and restart | Stress combinations, liquidity limits and alternative within-bar orderings. State which behaviors the data cannot reveal. |
| Many candidates or repeated tuning | Register all trials, including discarded variants, the search budget and the selection rule | Selection-adjusted inference, parameter neighborhoods and rank stability across windows. Keep final validation data separate. |

## 2. Specify each calculation

Review records the unit, frequency, evaluation window, comparator, minimum evidence, tolerance and permitted exclusions. Developer 1 calculates. Developer 2 reconstructs the key values from the underlying observations. Save differences even when they do not change the decision.

- **Return and risk.** With no external flows, total return is ending equity divided by starting equity minus one. Include costs and mark open positions. For a positive equity series, drawdown at each observation is one minus equity divided by its running high. Report the largest drawdown, peak and trough dates, first return to the previous peak and unrecovered losses at the end. An unrecovered episode has unknown final duration. State the observation frequency.
- **Risk-adjusted returns.** Sharpe compares mean excess return with its standard deviation. Sortino uses a declared target and downside deviation. Calmar compares annualized growth with maximum drawdown magnitude. Specify the reference rates, compounding, calendar and denominator conventions. Report undefined ratios as unavailable. Account for serial dependence before annualizing or estimating uncertainty.
- **Uncertainty.** Compare the candidate and benchmark on the same dates. Record the effect size, sample span, dependence, interval method and level. With dependent returns, a paired time-series block bootstrap may fit the question. Resample the same blocks for both sides, recompute the metric and check sensitivity to block length. Record seeds and repetition counts. See [Ledoit and Wolf on inference for differences in Sharpe ratios](https://www.ledoit.net/jef2008_abstract.htm).
- **Selection bias.** Save every candidate's comparable return series before selecting. The [Deflated Sharpe Ratio](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551) addresses Sharpe inflation under multiple testing and non-normal returns. The [probability of backtest overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) examines rank deterioration across partitions of a candidate panel. Neither can be inferred from a winner's final score. Disclose correlated trials and any omitted searches.
- **Stability.** Predeclare nearby settings and stress periods. Compare the distribution across windows, markets and plausible costs, including the worst cases. For stateful simulations, carry positions, balances and outstanding obligations across simulated time. Resampling finished returns alone cannot demonstrate order recovery. [Market replay has limits](https://arxiv.org/abs/1906.12010).
- **Final validation.** Freeze the chosen design and code before the separate test. Record first access. If the result is used to redesign the strategy, disclose that exposure and reserve new data for the next independent claim.

There is no universal minimum Sharpe ratio, sample count or significance cutoff. Explain why each rule fits the question and the available history. Mark tests that cannot be supported as unresolved. Explain any inapplicable tests before scoring.

## 3. Make several tests count toward one decision

Here is one optional rule for a [discovery plan](../templates/discovery/plan.json). Select it **before** starting the queue. It stops at the first reviewed candidate satisfying all required criteria. It does not rank every possible strategy.

1. Describe each required check and numerical limit in `constraints`. For a separate scorecard, include its path and SHA-256 digest in that field. Protect the registered copy and compare its digest before evaluation.
2. Set `metric` to describe a binary score. A complete, valid assessment scores **1** when every mandatory rule passes and **0** when any measured rule fails. Choose `direction` of `maximize` and `threshold` of `1`. Leave the distributed plan blank.
3. Save the actual values, uncertainty, units and evidence paths alongside the score. Developer 2 recalculates the score and checks the supporting evidence. Review submits the exact [stage fields](LOOP.md#3-follow-the-stage-protocol).

| Evidence | What Review should do |
| --- | --- |
| Complete and valid, at least one required rule missed | Submit score 0 at evaluation. At review, PASS confirms the calculation. The queue rejects the candidate and continues if budget remains. |
| Complete and valid, every required rule met | Submit score 1. A review PASS produces a development finalist. Reserve separate validation. |
| Required measurement missing or undefined | Do not invent a score. Keep the evaluation pending and request the missing evidence. Use explicit recovery only after the worker is idle. If it cannot be resolved, pause the study and report the blocker. |
| Checker finds a correctable implementation error | At check or review, use RETRY with the specific defect. Preserve the incorrect run. |
| Invalid inputs, prohibited data access or unresolved critical error | At a checker stage use BLOCK to end the search. At another stage suspend work with STOP. Preserve the incident and affected claims. |

A low but valid score never justifies rerunning until it improves. A scorecard assesses the measured criteria only. It cannot prove future profitability.

## 4. Verify the decision by hand

Run `python -B -m tests.test_scorecard` for a disposable [worked example](../tests/test_scorecard.py). It uses made-up equity paths, no cash flows and one matched reference. The two thresholds below demonstrate the mechanics only.

Suppose the reference grows from 100 to 110. Require at least three percentage points of extra return **and** at most 10% drawdown.

| Candidate equity path | Net return | Advantage | Maximum drawdown | Score and next action |
| --- | ---: | ---: | ---: | --- |
| 100 → 120 → 90 → 130 | 30% | 20 points | 25% | 0, keep looking |
| 100 → 105 → 102 → 115 | 15% | 5 points | 2.86% | 1, stop for validation |

The first candidate earned more and still failed its risk limit. The second passed those two checks. Four observations cannot support statistical confidence or a trading decision. This exercise demonstrates how to route results, with no automatic inference, deployment or independent review.
