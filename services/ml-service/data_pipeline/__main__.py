"""CLI: python -m data_pipeline build|check"""
import argparse
import os
import sys
from pathlib import Path

from .build import build
from .checks import run_checks


def main() -> int:
    p = argparse.ArgumentParser(prog="data_pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build artifacts and run the leakage check")
    b.add_argument("--dataset", choices=["sparkov", "ieee_cis"], required=True)
    b.add_argument("--raw", type=Path, help="folder with the raw CSV files (default: data/raw/<dataset>)")
    b.add_argument("--out", type=Path, default=Path("data/processed"))
    c = sub.add_parser("check", help="re-run the leakage check on existing artifacts")
    c.add_argument("version_dir", type=Path)
    a = p.parse_args()

    if a.cmd == "check":
        target = a.version_dir
    else:
        salt = os.environ.get("CARD_TOKEN_SALT")
        if not salt:
            p.error("set the CARD_TOKEN_SALT environment variable (see README)")
        config = Path(__file__).parent / "config" / f"{a.dataset}.yaml"
        target = build(config, a.raw or Path("data/raw") / a.dataset, a.out, salt)
        print(f"artifacts: {target}")
    ok, log = run_checks(target)
    print(log, end="")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
