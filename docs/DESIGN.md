# Design reference

Edit the eight JSON documents under `study/design/`. Leave unknown choices as `null` or empty lists while drafting. Keep all the original keys. Fill text fields with nonblank strings and list fields with one or more nonblank strings unless specified below.

Every file includes `schema_version` (keep `1`) and `extensions` (an object for additional study-specific fields). Put custom properties inside that object. The checker rejects unknown core fields, repeated JSON keys and non-finite numbers. Use UTF-8 JSON. For amounts, record units and use exact decimal strings or integer counts of a defined unit.

## What each file controls

| Local design file | How to complete it |
| --- | --- |
| [identity.json](../templates/design/identity.json) | Keep the generated `study_id`. Set `revision` to a positive integer greater than any prior revision for a new freeze. `predecessor` can be text or null. `authority` stays `NONE`. |
| [asset.json](../templates/design/asset.json) | Add instrument objects to `instruments`. See the instrument rules below. |
| [venue.json](../templates/design/venue.json) | Describe `market`, `constraints`, `costs` and their dated `source`. Explain assumptions when observations are unavailable. |
| [clock.json](../templates/design/clock.json) | Define `calendar`, `timezone`, `observation`, `availability`, `decision_cutoff`, `effective_time`, `tie_break` and `gaps`. State how simultaneous or missing events are handled. |
| [strategy.json](../templates/design/strategy.json) | Describe `hypothesis`, `falsifier`, `inputs` (list), `state` and `output`. Set `parameters` to an object, using `{}` for a rule with no tunable inputs. |
| [ledger.json](../templates/design/ledger.json) | Describe `opening_resources`, `precision`, `valuation`, `fees`, `exposure`, `reservations`, `settlement` and `restart`. Specify which events can change holdings and how to reconcile them. |
| [experiment.json](../templates/design/experiment.json) | Enter `question`, `prior_exposure`, `windows`, `sensitivity` and `selection`. Supply lists for `datasets`, `candidates`, `benchmarks` and `metrics`. Give versions, cutoffs and selection rules precisely enough to reproduce the comparison. |
| [acceptance.json](../templates/design/acceptance.json) | List `tests`. Describe `tolerances`, `failure_criteria`, `independent_checks` and `scope`. `exceptions` is a list that may remain empty. |

## Instrument rules

Each entry in `asset.json`'s `instruments` array needs five strings.

| Key | Meaning |
| --- | --- |
| `symbol` | A unique study symbol. Digits and punctuation are allowed. Qualify duplicate symbols by market. |
| `product` | The instrument type. Use `expiring_contract` to enable the contract checks below. |
| `unit` | What one unit represents. |
| `currency` | Quotation or accounting currency. Define any conversion convention separately. |
| `precision` | Valid increments and rounding rules. |

For `expiring_contract`, add `multiplier` as a positive decimal string, `expiry` as a valid `YYYY-MM-DD` date and `settlement` as text. Use the optional instrument-level `extensions` object for product terms such as calendar references or lifecycle events. The checker cannot infer terms for other products. Define and test your own treatment of risk, funding, conversion and settlement as applicable.

## Strategy outputs

| `strategy.output` | Meaning | Venue and ledger |
| --- | --- | --- |
| `signals` | Predictions, ranks or other research observations | Keep the operational fields null. Fill in `inapplicable_reason` in **both** files. Limit the claim to the signal. |
| `targets` | Desired holdings or weights | Fill in execution and accounting assumptions. Keep both `inapplicable_reason` values null. |
| `proposals` | Proposed actions with timing and resource constraints | Use the same venue and ledger requirements as targets. |

## Implementing a study

1. Convert inputs into [observations](../lab/interfaces.py) with offset-aware occurrence and availability times. Apply your own revision, order and gap rules. `as_of` keeps only observations whose two timestamps are at or before the cutoff, in supplied order.
2. Implement `Strategy.decide` as a pure function of eligible inputs, the previous state, parameters and, when applicable, a detached account snapshot. Return a stable decision ID and the next state. Avoid I/O or modifying the inputs.
3. For portfolio studies, have `ExecutionModel.model` convert decisions into simulated events under stated assumptions. `Ledger.apply` is responsible for each financial change. Preserve event IDs through restarts so a duplicate cannot debit the account twice.
4. Test the implementation independently. [Synthetic cases](../tests/test_interfaces.py) demonstrate timing and accounting checks. [Sample specifications](../tests/samples.py) live exclusively in the tests.

The [schema](../schemas/design.schema.json) describes the eight documents grouped by filename stem. The [validator](../lab/contracts.py) checks the subset of schema keywords used here and applies cross-file readiness rules. Design checks never execute strategy code. The optional [discovery controller](LOOP.md) can run an explicitly selected local worker and compare its reviewed score with a predeclared threshold.
