# Baseline evaluation: lgbm-v1.0.0 (PFD-25)

Dataset sparkov `14a8d3e5a9da`, validation split: 277,859 transactions, 1,221 fraud (0.44 %). The test split was not read.

## Targets (SRS FR-3)

| Target | Result | Status |
|---|---:|---|
| PR-AUC >= 0.85 | 0.8990 | met |
| Recall >= 0.8 at score >= 0.35 | 0.8354 | met |
| FPR <= 4.0 % at score >= 0.35 | 0.094 % | met |

The SRS sets these targets for the IEEE-CIS test split. Results here are for Sparkov validation, so they do not close FR-3.

## Comparison with rules baseline B1

| Metric (validation split) | B1 rules | M1 LightGBM |
|---|---:|---:|
| PR-AUC | 0.3487 | 0.8990 |
| ROC-AUC | 0.8581 | 0.9986 |
| Recall at FPR <= 4 % | 72.81 % | 99.10 % |
| Recall at FPR <= 1 % | 63.72 % | 97.46 % |
| Recall at score >= 0.35 | 44.47 % | 83.54 % |
| Precision at score >= 0.35 | 32.44 % | 79.69 % |
| FPR at score >= 0.35 | 0.409 % | 0.094 % |
| False alarms at score >= 0.35 | 1,131 | 260 |
| Prevented loss at score >= 0.35 | 77.55 % | 87.25 % |

- Recall gap at FPR <= 1 %: 33.7 pp, 95 % CI [31.1, 36.4] (paired bootstrap, 1000 samples).
- If any fired rule raises an alert, B1 catches 72.81 % of fraud at FPR 2.603 %. For the same recall LightGBM needs FPR 0.027 %.

## Decisions at the FR-4 thresholds

| Model | Decision | Legitimate | Fraud |
|---|---|---:|---:|
| LightGBM | ALLOW | 276,378 | 201 |
| LightGBM | MANUAL_REVIEW | 229 | 225 |
| LightGBM | DECLINE | 31 | 795 |
| B1 | ALLOW | 275,507 | 678 |
| B1 | MANUAL_REVIEW | 872 | 100 |
| B1 | DECLINE | 259 | 443 |

LightGBM confusion matrix (flagged = review or decline): TP 1,020, FP 260, FN 201, TN 276,378.

## Calibration

Platt scaling was fitted on the last part of train. It makes the score comparable with 0.35 / 0.80.

| Score from | to | Transactions | Mean score | Actual fraud rate |
|---:|---:|---:|---:|---:|
| 0 | 0.01 | 274,454 | 0.0001 | 0.0002 |
| 0.01 | 0.05 | 1,244 | 0.0224 | 0.0289 |
| 0.05 | 0.2 | 669 | 0.1034 | 0.1061 |
| 0.2 | 0.35 | 212 | 0.2652 | 0.2406 |
| 0.35 | 0.8 | 454 | 0.5734 | 0.4956 |
| 0.8 | 1.0 | 826 | 0.9538 | 0.9625 |

Brier score: 0.001143.

Alternative thresholds, chosen on the end of train and applied to validation:

| Target FPR | Threshold | Actual FPR | Recall | Precision |
|---:|---:|---:|---:|---:|
| 4.0 % | 0.0007 | 3.762 % | 99.10 % | 10.42 % |
| 1.0 % | 0.0081 | 0.898 % | 97.05 % | 32.31 % |
| 0.1 % | 0.3284 | 0.100 % | 83.95 % | 78.66 % |

## Class imbalance (risk R1)

| Class weight | scale_pos_weight | Trees | PR-AUC, end of train |
|---|---:|---:|---:|
| none | 1.0 | 434 | 0.9421 |
| sqrt (used) | 13.11 | 728 | 0.9393 |
| full | 171.94 | 786 | 0.9360 |

## Would hour_of_day help?

| Features | PR-AUC | Recall at FPR <= 1 % | Recall at FPR <= 0.1 % |
|---|---:|---:|---:|
| Contract, 7 features (served) | 0.8990 | 97.46 % | 83.95 % |
| Contract + hour_of_day | 0.9455 | 98.77 % | 90.91 % |

Recall gain at FPR <= 0.1 %: 7.0 pp, 95 % CI [5.2, 8.9].

## Feature importance (share of gain)

| Feature | Share |
|---|---:|
| `card_24hr_spend` | 69.2 % |
| `card_24hr_count` | 11.0 % |
| `amount` | 6.7 % |
| `card_7d_count` | 6.4 % |
| `merchant_category_code` | 5.6 % |
| `ip_velocity_kmh` | 0.9 % |
| `card_1hr_count` | 0.2 % |

## B1 rules

| Rule | Thresholds | Weight | Train recall | Train FPR |
|---|---|---:|---:|---:|
| `night_large_amount` | min_amount 1000 | 0.5531 | 10.62 % | 0.050 % |
| `night_large_amount` | min_amount 700 | 0.7605 | 37.78 % | 0.100 % |
| `night_large_amount` | min_amount 500 | 0.144 | 40.78 % | 0.203 % |
| `night_large_amount` | min_amount 300 | 0.2586 | 55.04 % | 0.441 % |
| `night_large_amount` | min_amount 225 | 0.1647 | 64.13 % | 0.709 % |
| `velocity_1h_high` | min_count 5 | 0.2004 | 1.66 % | 0.039 % |
| `velocity_1h_high` | min_count 4 | 0.086 | 5.52 % | 0.277 % |
| `amount_spike` | min_ratio 1, min_amount 1000 | 0.257 | 12.54 % | 0.211 % |
| `amount_spike` | min_ratio 1, min_amount 700 | 0.4622 | 41.60 % | 0.407 % |
| `amount_spike` | min_ratio 1, min_amount 500 | 0.0301 | 43.95 % | 0.848 % |
| `impossible_travel` | min_kmh 50000 | 0.0375 | 0.25 % | 0.038 % |
| `impossible_travel` | min_kmh 20000 | 0.0343 | 0.60 % | 0.094 % |
| `impossible_travel` | min_kmh 10000 | 0.0254 | 1.05 % | 0.196 % |
| `impossible_travel` | min_kmh 5000 | 0.0245 | 1.90 % | 0.392 % |
| `impossible_travel` | min_kmh 2000 | 0.0218 | 4.16 % | 0.981 % |

A rule can have several levels, from strict to broad. Rules missing from the table carried no signal on train.

## Limitations

- Sparkov is generated data with simple fraud patterns. Expect clearly lower quality on real payments. Only the comparison between approaches is claimed.
- Quality drops over time: PR-AUC is 0.9393 at the end of train and 0.8990 on validation, where fraud is also rarer. The test split may be lower still.
- IEEE-CIS has not been evaluated yet (E7 in the evaluation plan is open).
- `ip_velocity_kmh` is based on merchant coordinates because the dataset has no IP addresses.
- B1 is our own rule set from the evaluation plan, because PFD-16 does not list exact rules. The "new merchant" rule is missing: the contract has no merchant history. Update this table if PFD-16 changes the rules.
- B1 uses the hour of the day, the served model does not.
- Hyperparameters are reasonable defaults, not the result of an Optuna search.
