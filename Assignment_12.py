from __future__ import annotations

import argparse
from pathlib import Path
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

TARGETS = ("churn", "exited", "attrition", "is_churn")
FLAG_MAP = {"yes": 1, "true": 1, "1": 1, "y": 1, "no": 0, "false": 0, "0": 0, "n": 0}


def load_data(file_path: Path | None) -> pd.DataFrame:
    if file_path:
        return pd.read_csv(file_path)
    return pd.DataFrame({
        "customer_id": ["C001", "C002", "C003", "C004", "C005", "C006", "C007", "C008"],
        "gender": ["Female", "Male", "Female", "Male", np.nan, "Female", "Male", "Female"],
        "contract": ["Month-to-month", "One year", "Month-to-month", "Two year", "Month-to-month", "One year", "Month-to-month", "Two year"],
        "tenure": [2, 24, 5, 48, 1, 18, 3, 36],
        "monthly_charges": [70.5, 55.2, 92.1, 45.0, 88.4, 64.8, 105.0, 52.7],
        "total_charges": [141.0, 1324.8, np.nan, 2160.0, 88.4, 1166.4, 315.0, 1897.2],
        "churn": ["Yes", "No", "Yes", "No", "Yes", "No", "Yes", "No"],
    })


def clean_data(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    out = df.copy()
    out.columns = [c.strip().lower().replace(" ", "_") for c in out.columns]
    target = next((c for c in TARGETS if c in out.columns), None)
    if not target:
        raise ValueError("Missing churn target column.")

    for c in out.select_dtypes(include=["object", "string"]).columns:
        out[c] = out[c].astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA, "none": pd.NA})
        if c != target:
            num = pd.to_numeric(out[c], errors="coerce")
            if num.notna().mean() >= 0.8:
                out[c] = num

    for c in out.select_dtypes(include=np.number).columns:
        out[c] = out[c].fillna(out[c].median())
    for c in out.select_dtypes(include=["object", "string", "category"]).columns:
        mode = out[c].mode(dropna=True)
        out[c] = out[c].fillna(mode.iloc[0] if not mode.empty else "Unknown")

    out["churn_flag"] = out[target].astype("string").str.lower().map(FLAG_MAP)
    if out["churn_flag"].isna().any():
        raise ValueError("Unrecognized churn target values.")
    return out, target


def summarize_and_plot(df: pd.DataFrame, target: str, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "cleaned_customer_churn.csv", index=False)

    num_cols = [c for c in df.select_dtypes(include=np.number).columns if c != "churn_flag"]
    cat_cols = [c for c in df.select_dtypes(include=["object", "string", "category"]).columns if c not in {target, "customer_id"}]

    patterns = []
    for c in cat_cols:
        g = df.groupby(c, dropna=False)["churn_flag"].mean() * 100
        if len(g) > 1:
            patterns.append((c, f"Max churn in {g.idxmax()} ({g.max():.1f}%)", float(g.max() - g.min())))
    for c in num_cols:
        corr = df[[c, "churn_flag"]].corr().iloc[0, 1]
        if pd.notna(corr):
            patterns.append((c, "Positive corr" if corr > 0 else "Negative corr", abs(float(corr)) * 100))

    patterns_df = pd.DataFrame(patterns, columns=["feature", "pattern", "score"]).sort_values("score", ascending=False)
    patterns_df.to_csv(out_dir / "significant_churn_patterns.csv", index=False)

    fig, ax = plt.subplots(figsize=(6, 4))
    df[target].value_counts().plot(kind="bar", ax=ax, color=["#4c78a8", "#e45756"])
    ax.set_title("Churn Distribution")
    fig.tight_layout()
    fig.savefig(out_dir / "churn_distribution.png", dpi=150)
    plt.close(fig)

    print(f"Rows: {len(df)} | Churn rate: {df['churn_flag'].mean() * 100:.2f}%")
    if not patterns_df.empty:
        print(patterns_df.round(2).to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--file", type=Path)
    p.add_argument("--output", type=Path, default=Path("eda_output"))
    args = p.parse_args()
    cleaned, churn_col = clean_data(load_data(args.file))
    summarize_and_plot(cleaned, churn_col, args.output)