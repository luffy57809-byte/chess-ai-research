"""Step 4: agreement, per-model / per-phase means with confidence intervals, mixed model."""
import argparse
import numpy as np
import pandas as pd
from .sheets import SCORES


def weighted_kappa(a, b, k=3):
    """Quadratic-weighted Cohen's kappa for integer scores 0..k-1."""
    obs = np.zeros((k, k))
    for x, y in zip(a, b):
        obs[int(x), int(y)] += 1
    obs /= obs.sum()
    exp = np.outer(obs.sum(1), obs.sum(0))
    w = np.array([[(i - j) ** 2 for j in range(k)] for i in range(k)])
    denom = (w * exp).sum()
    return float("nan") if denom == 0 else 1 - (w * obs).sum() / denom


def claim_pct(df, path):
    """Percent of checkable claims that are true; NaN if not recorded or no claims."""
    if "claims_total" not in df or "claims_correct" not in df:
        return np.nan
    total = pd.to_numeric(df["claims_total"].str.strip(), errors="coerce")
    correct = pd.to_numeric(df["claims_correct"].str.strip(), errors="coerce")
    bad = df.loc[total.isna() | correct.isna() | (correct > total) | (correct < 0), "item_id"].tolist()
    if bad:
        raise SystemExit(f"{path}: fix claims_total / claims_correct in items {bad[:5]}")
    return correct / total.where(total > 0) * 100


def load_scores(paths):
    frames = []
    for path in paths:
        df = pd.read_csv(path, keep_default_na=False, dtype=str)
        for col in SCORES:
            raw = df[col].str.strip().str.upper()
            bad = df.loc[~raw.isin(["0", "1", "2", "NA"]), "item_id"].tolist()
            if bad:
                raise SystemExit(f"{path}: '{col}' must be 0, 1, 2 or NA. Fix items {bad[:5]}")
            df[col] = pd.to_numeric(raw.where(raw != "NA"))
        df["evaluator"] = path
        # percent of applicable points, so NA categories don't count against a model
        df["score_pct"] = df[SCORES].sum(axis=1) / (df[SCORES].notna().sum(axis=1) * 2) * 100
        df["claim_pct"] = claim_pct(df, path)
        frames.append(df[["item_id", "evaluator", "score_pct", "claim_pct"] + SCORES])
    return pd.concat(frames)


def bootstrap_ci(df, col="score_pct", reps=5000, seed=42):
    """95% CI of the mean, resampling POSITIONS (not rows), since rows share positions."""
    g = df.groupby("position_id")[col].agg(["sum", "count"]).to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(g), (reps, len(g)))
    means = g[idx, 0].sum(1) / g[idx, 1].sum(1)
    return np.percentile(means, [2.5, 97.5])


def summarise(df, by, col="score_pct"):
    rows = []
    for name, group in df.dropna(subset=[col]).groupby(by):
        lo, hi = bootstrap_ci(group, col)
        rows.append({**dict(zip(by, name)), "positions": group.position_id.nunique(),
                     "mean_pct": round(group[col].mean(), 1), "ci_low": round(lo, 1), "ci_high": round(hi, 1)})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scores", nargs="+")
    ap.add_argument("--key", default="key_PRIVATE.csv")
    args = ap.parse_args()
    scores = load_scores(args.scores)
    key = pd.read_csv(args.key, dtype=str)
    df = scores.merge(key, on="item_id", validate="many_to_one")

    if len(args.scores) == 2:
        print("Agreement between evaluators (before any discussion):")
        for col in SCORES:
            wide = df.pivot(index="item_id", columns="evaluator", values=col).dropna()
            if len(wide):
                print(f"  {col:13s} kappa={weighted_kappa(wide.iloc[:, 0], wide.iloc[:, 1]):.2f} (n={len(wide)})")
    else:
        print("Agreement needs exactly two evaluators. Treat one-rater results as preliminary.")

    for by in (["model"], ["phase"], ["model", "phase"]):
        out = summarise(df, by)
        print("\n" + out.to_string(index=False))
        out.to_csv(f"summary_{'_'.join(by)}.csv", index=False)

    if df.claim_pct.notna().any():
        for by in (["model"], ["phase"], ["model", "phase"]):
            out = summarise(df, by, "claim_pct")
            print("\nClaim accuracy (% of claims true):\n" + out.to_string(index=False))
            out.to_csv(f"claims_{'_'.join(by)}.csv", index=False)

    try:
        import statsmodels.formula.api as smf
        item = df.groupby(["item_id", "position_id", "model", "phase"], as_index=False).score_pct.mean()
        fit = smf.mixedlm("score_pct ~ C(model) * C(phase)", item, groups=item.position_id).fit()
        print("\nMixed model (random intercept for position; scores averaged over evaluators):")
        print(fit.summary())
    except Exception as e:
        print(f"\nMixed model not fitted: {e}")


if __name__ == "__main__":
    main()
