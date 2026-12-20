"""
Preprocessing for the NASA/JPL Small-Body Database export (Kaggle "Asteroid Dataset").

1. Download https://www.kaggle.com/datasets/sakhawat18/asteroid-dataset  (dataset.csv, ~456 MB,
   958,524 rows x 45 columns). It is NOT committed: it exceeds GitHub's 100 MB limit.
2. python dataset/prepare_dataset.py --data path/to/dataset.csv
   -> prints the cleaning summary and checks the PHA rule against the catalogue flag.

The research pipeline (research/uncertainty_conformal.py) applies exactly these steps,
then adds the label-stability columns and writes the committed samples:
   dataset/asteroids_sample.csv  - every PHA + every fragile label + ~20k random objects
   dataset/catalog_seed.csv      - 500 objects used to seed the PHP catalogue
"""
import argparse

import pandas as pd

USECOLS = ["id", "full_name", "neo", "pha", "class", "H", "diameter", "albedo",
           "e", "a", "q", "i", "om", "w", "tp", "moid",
           "sigma_e", "sigma_q", "sigma_i", "sigma_om", "sigma_w"]


def clean(df: pd.DataFrame) -> pd.DataFrame:
    before = len(df)
    df = df[df["pha"].isin(["Y", "N"])]            # 19,921 rows have no PHA flag
    df = df[df["H"].notna() & df["moid"].notna()]   # label inputs must exist
    df = df[df["e"] < 1]                            # 4 hyperbolic/parabolic orbits
    print(f"rows: {before:,} -> {len(df):,}")
    return df.reset_index(drop=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    args = ap.parse_args()
    df = clean(pd.read_csv(args.data, usecols=USECOLS, low_memory=False))
    y = df["pha"].eq("Y")
    rule = df["moid"].le(0.05) & df["H"].le(22.0)
    print(f"PHA: {y.sum():,} ({y.mean():.4%})")
    print("catalogue flag vs rule (moid<=0.05 & H<=22):")
    print(pd.crosstab(df["pha"], rule.rename("rule")))
    print("missing share:\n", df[["diameter", "albedo", "sigma_e"]].isna().mean().round(3))


if __name__ == "__main__":
    main()
