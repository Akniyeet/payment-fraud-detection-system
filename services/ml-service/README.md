# ML service (FR-3)

1. [Dataset pipeline](#dataset-pipeline-pfd-24) (PFD-24)
2. [Model training](#model-training-pfd-25) (PFD-25)

## Dataset pipeline (PFD-24)

Turns raw Sparkov / IEEE-CIS files into versioned train/val/test artifacts with a strict
chronological 70/15/15 split and an automatic leakage check (risk R4).

## Run

All commands are run from `services/ml-service`. Python 3.10-3.13.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest

export CARD_TOKEN_SALT="$(openssl rand -hex 32)"   # generate once, share privately, never commit
python -m data_pipeline build --dataset sparkov
python -m data_pipeline build --dataset ieee_cis
python -m data_pipeline check data/processed/sparkov/<version>
```

`build` runs the check itself and exits with code 1 if it fails.

| Dataset | Kaggle source | Put files into |
|---|---|---|
| Sparkov | `kartik2112/fraud-detection` | `data/raw/sparkov/` : `fraudTrain.csv`, `fraudTest.csv` |
| IEEE-CIS | competition `ieee-fraud-detection` | `data/raw/ieee_cis/` : `train_transaction.csv`, `train_identity.csv` |

## Output: `data/processed/<dataset>/<version>/`

| File | Content |
|---|---|
| `features/{train,val,test}.parquet` | Model input, no labels |
| `labels/{train,val,test}.parquet` | `transaction_id`, `is_fraud` |
| `replay/{train,val,test}.jsonl.gz` | Request payloads for the generator, no labels |
| `parity_sample.jsonl` | 1,000 requests from at least 10 cards, interleaved in time, with expected feature values, for the Go parity test (start from an empty Redis) |
| `feature_schema.yaml` | Copy of the contract used |
| `manifest.json` | Config, input and output checksums, cleaning counts, split statistics |
| `leakage_check.log` | Proof for the task |

`<version>` is a hash of the config, schema, input files, salt and pipeline version. The same
inputs give the same version. File checksums are also equal when library versions are equal.

## Rules

- **Split.** Boundaries are time values, so equal timestamps never land in two splits.
  `max(train) < min(val)` and `max(val) < min(test)`.
- **Cards appear in several splits.** This is intended: a time split predicts the future of known
  cards. What must not overlap is transactions and time.
- **Features.** Computed on the full timeline, looking only backwards, so a validation card keeps
  its earlier history. The check replays payloads one by one through a separate online
  implementation (`RedisReference`) and compares the results.
- **Imputation.** Contract features use fixed defaults from the schema, so Go can do the same.
  Offline-only IEEE-CIS columns stay empty for LightGBM, or get train-only medians with
  `offline_only_impute: median`.
- **Card tokens.** HMAC-SHA-256 with a secret salt. Names, addresses and birth dates are not read.

## Known limits

- Neither dataset has IP addresses. For Sparkov, `ip_velocity_kmh` uses the merchant coordinates,
  sent as `geo_lat` / `geo_lon`. These two fields are not in the FR-1 API schema yet.
- IEEE-CIS has no location, MCC, merchant or customer id. `ip_velocity_kmh` and
  `merchant_category_code` are constant there, and the card token is an approximation
  (`card1 + addr1 + first-use day`).
- IEEE-CIS `offline_*` columns cannot be computed by the Go service.
- The MCC codes for Sparkov categories are our own mapping (`config/sparkov.yaml`).

## Model training (PFD-25)

```bash
brew install libomp        # macOS only, once: LightGBM needs it
python -m training --data data/processed/sparkov/<version>
```

Takes about 4 minutes on 2 CPU cores. Writes `models/<model_version>/`:

| File | Content |
|---|---|
| `model.txt` | Native LightGBM model |
| `metadata.json` | Feature order, MCC categories, calibration, thresholds, hyperparameters, training date, library versions |
| `metrics.json`, `evaluation_report.md` | Validation results and comparison with rules B1 |
| `rules_b1.yaml` | Fitted B1 thresholds and weights, input for the Go rules engine (PFD-16) |

How the score is computed: `probability = sigmoid(a * raw_score + b)`, where `a` and `b` are in
`metadata.json` under `calibration`. Do not use LightGBM's own probability: class weights inflate it.

- The end of train is used for early stopping and calibration, validation only for the report.
- The test split cannot be loaded by this code. It is locked until the final M3 experiments.
- The same data, config and platform give the same `model.txt`. Another CPU type may give small differences.
