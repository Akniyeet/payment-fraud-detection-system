"""Markdown report. Every number comes from metrics.json."""


def pct(v, digits=2):
    return f"{100 * v:.{digits}f} %"


def comparison_table(m: dict) -> str:
    a, b = m["lightgbm"], m["rules_b1"]
    sa, sb = m["at_srs_thresholds"]["lightgbm"], m["at_srs_thresholds"]["rules_b1"]
    rows = [("PR-AUC", f"{b['pr_auc']:.4f}", f"{a['pr_auc']:.4f}"),
            ("ROC-AUC", f"{b['roc_auc']:.4f}", f"{a['roc_auc']:.4f}"),
            ("Recall at FPR <= 4 %", pct(b["recall_at_fpr_4pct"]), pct(a["recall_at_fpr_4pct"])),
            ("Recall at FPR <= 1 %", pct(b["recall_at_fpr_1pct"]), pct(a["recall_at_fpr_1pct"])),
            ("Recall at score >= 0.35", pct(sb["recall"]), pct(sa["recall"])),
            ("Precision at score >= 0.35", pct(sb["precision"]), pct(sa["precision"])),
            ("FPR at score >= 0.35", pct(sb["fpr"], 3), pct(sa["fpr"], 3)),
            ("False alarms at score >= 0.35", f"{sb['fp']:,}", f"{sa['fp']:,}"),
            ("Prevented loss at score >= 0.35", pct(sb["prevented_loss"]), pct(sa["prevented_loss"]))]
    return "\n".join(["| Metric (validation split) | B1 rules | M1 LightGBM |", "|---|---:|---:|"]
                     + [f"| {n} | {x} | {y} |" for n, x, y in rows])


def render(cfg: dict, meta: dict, m: dict, rules: dict) -> str:
    t, a, h, s = cfg["targets"], m["lightgbm"], m["lightgbm_without_hour"], m["at_srs_thresholds"]["lightgbm"]
    any_, gap, hgap = m["rules_b1_any_rule"], m["recall_gap_vs_b1_at_fpr_1pct"], m["recall_gap_hour_at_fpr_0.1pct"]

    def mark(ok):
        return "met" if ok else "NOT met"

    def tier_rows(name, d):
        return [f"| {name} | {k} | {v['legit']:,} | {v['fraud']:,} |" for k, v in d.items()]

    out = [
        f"# Baseline evaluation: {meta['model_version']} (PFD-25)", "",
        f"Dataset {meta['data']['dataset']} `{meta['data']['version']}`, validation split: {m['rows']:,} transactions, "
        f"{m['fraud']:,} fraud ({pct(m['fraud_rate'])}). The test split was not read.", "",
        "## Targets (SRS FR-3)", "", "| Target | Result | Status |", "|---|---:|---|",
        f"| PR-AUC >= {t['pr_auc']} | {a['pr_auc']:.4f} | {mark(a['pr_auc'] >= t['pr_auc'])} |",
        f"| Recall >= {t['recall']} at score >= 0.35 | {s['recall']:.4f} | {mark(s['recall'] >= t['recall'])} |",
        f"| FPR <= {pct(t['fpr'], 1)} at score >= 0.35 | {pct(s['fpr'], 3)} | {mark(s['fpr'] <= t['fpr'])} |", "",
        "The SRS sets these targets for the IEEE-CIS test split. Results here are for Sparkov validation, so they do "
        "not close FR-3.", "",
        "## Comparison with rules baseline B1", "", comparison_table(m), "",
        f"- Recall gap at FPR <= 1 %: {100 * gap['mean']:.1f} pp, 95 % CI [{100 * gap['ci95'][0]:.1f}, "
        f"{100 * gap['ci95'][1]:.1f}] (paired bootstrap, {cfg['bootstrap_samples']} samples).",
        f"- If any fired rule raises an alert, B1 catches {pct(any_['recall'])} of fraud at FPR {pct(any_['fpr'], 3)}. "
        f"For the same recall LightGBM needs FPR {pct(m['lightgbm_fpr_at_b1_recall'], 3)}.", "",
        "## Decisions at the FR-4 thresholds", "", "| Model | Decision | Legitimate | Fraud |", "|---|---|---:|---:|",
        *tier_rows("LightGBM", m["tiers"]["lightgbm"]), *tier_rows("B1", m["tiers"]["rules_b1"]), "",
        f"LightGBM confusion matrix (flagged = review or decline): TP {s['tp']:,}, FP {s['fp']:,}, FN {s['fn']:,}, "
        f"TN {s['tn']:,}.", "",
        "## Calibration", "",
        "Platt scaling was fitted on the last part of train. It makes the score comparable with 0.35 / 0.80.", "",
        "| Score from | to | Transactions | Mean score | Actual fraud rate |", "|---:|---:|---:|---:|---:|",
        *[f"| {r['from']} | {r['to']} | {r['count']:,} | {r['mean_predicted']:.4f} | {r['actual_fraud_rate']:.4f} |"
          for r in m["calibration_check"]["bins"]], "",
        f"Brier score: {m['calibration_check']['brier']:.6f}.", "",
        "Alternative thresholds, chosen on the end of train and applied to validation:", "",
        "| Target FPR | Threshold | Actual FPR | Recall | Precision |", "|---:|---:|---:|---:|---:|",
        *[f"| {pct(float(k), 1)} | {v['threshold']:.4f} | {pct(v['fpr'], 3)} | {pct(v['recall'])} | {pct(v['precision'])} |"
          for k, v in m["operating_points_from_tune"].items()], "",
        "## Class imbalance (risk R1)", "",
        "| Class weight | scale_pos_weight | Trees | PR-AUC, end of train |", "|---|---:|---:|---:|",
        *[f"| {k}{' (used)' if k == cfg['class_weight'] else ''} | {v['scale_pos_weight']} | {v['trees']} | {v['tune_pr_auc']:.4f} |"
          for k, v in m["class_weight_comparison"].items()], "",
        "## What hour_of_day adds", "", "| Features | PR-AUC | Recall at FPR <= 1 % | Recall at FPR <= 0.1 % |",
        "|---|---:|---:|---:|",
        f"| Without hour_of_day, 7 features | {h['pr_auc']:.4f} | {pct(h['recall_at_fpr_1pct'])} | {pct(h['recall_at_fpr_0.1pct'])} |",
        f"| With hour_of_day, 8 features (served) | {a['pr_auc']:.4f} | {pct(a['recall_at_fpr_1pct'])} | {pct(a['recall_at_fpr_0.1pct'])} |", "",
        f"Recall gain at FPR <= 0.1 %: {100 * hgap['mean']:.1f} pp, 95 % CI [{100 * hgap['ci95'][0]:.1f}, "
        f"{100 * hgap['ci95'][1]:.1f}].", "",
        "## Feature importance (share of gain)", "", "| Feature | Share |", "|---|---:|",
        *[f"| `{k}` | {pct(v, 1)} |" for k, v in m["importance_gain_share"].items()], "",
        "## B1 rules", "", "| Rule | Thresholds | Weight | Train recall | Train FPR |", "|---|---|---:|---:|---:|",
        *[f"| `{k}` | {', '.join(f'{p} {v}' for p, v in r['params'].items())} | {r['weight']} | {pct(r['train_recall'])} | "
          f"{pct(r['train_fpr'], 3)} |" for k, levels in rules["rules"].items() for r in levels], "",
        "A rule can have several levels, from strict to broad. Rules missing from the table carried no signal on train.", "",
        "## Limitations", "",
        "- Sparkov is generated data with simple fraud patterns. Expect clearly lower quality on real payments. "
        "Only the comparison between approaches is claimed.",
        f"- Quality drops over time: PR-AUC is {m['class_weight_comparison'][cfg['class_weight']]['tune_pr_auc']:.4f} at the "
        f"end of train and {a['pr_auc']:.4f} on validation, where fraud is also rarer. The test split may be lower still.",
        "- IEEE-CIS has not been evaluated yet (E7 in the evaluation plan is open).",
        "- `ip_velocity_kmh` is based on merchant coordinates because the dataset has no IP addresses.",
        "- B1 is our own rule set from the evaluation plan, because PFD-16 does not list exact rules. The "
        "\"new merchant\" rule is missing: the contract has no merchant history. Update this table if PFD-16 changes the rules.",
        "- Night fraud is very pronounced in Sparkov, so `hour_of_day` will probably help less on real payments. "
        "The hour is UTC, not the customer's local time.",
        "- Hyperparameters are reasonable defaults, not the result of an Optuna search.", "",
    ]
    return "\n".join(out)
