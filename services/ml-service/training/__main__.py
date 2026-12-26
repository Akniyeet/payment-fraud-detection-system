"""CLI: python -m training --data data/processed/sparkov/<version>"""
import argparse
from pathlib import Path

from .train import run


def main() -> None:
    p = argparse.ArgumentParser(prog="training")
    p.add_argument("--data", type=Path, required=True, help="dataset version folder made by data_pipeline")
    p.add_argument("--config", type=Path, default=Path(__file__).parent / "config.yaml")
    p.add_argument("--out", type=Path, default=Path("models"))
    a = p.parse_args()
    out = run(a.data, a.config, a.out)
    print((out / "evaluation_report.md").read_text(encoding="utf-8"))
    print(f"saved to {out}")


if __name__ == "__main__":
    main()
