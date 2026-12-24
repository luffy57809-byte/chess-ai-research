"""Step 3: make a shuffled, blind scoring sheet per evaluator, plus a private key."""
import argparse, csv, json, os, random

SCORES = ["core", "tactical", "strategic", "completeness"]
EXTRA = ["claims_total", "claims_correct", "concepts_total", "concepts_found", "notes"]
SHOWN = ["item_id", "position_id", "fen", "side", "history", "move", "best_move", "best_line", "response"]


def make_sheets(positions, records, evaluators, seed, outdir="."):
    key_path = os.path.join(outdir, "key_PRIVATE.csv")
    if os.path.exists(key_path):
        raise SystemExit(f"{key_path} exists. Not overwriting, to protect scores already entered.")
    by_id = {p["position_id"]: p for p in positions}
    records = sorted(records, key=lambda r: (r["position_id"], r["label"]))
    random.Random(seed).shuffle(records)
    items, key = [], []
    for i, r in enumerate(records, 1):
        item = f"E{i:04d}"
        items.append({**by_id[r["position_id"]], "item_id": item, "response": r["response"]})
        key.append({"item_id": item, "position_id": r["position_id"], "model": r["label"],
                    "model_version": r["model_version"], "phase": by_id[r["position_id"]]["phase"]})
    with open(key_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(key[0]))
        w.writeheader()
        w.writerows(key)
    for n, name in enumerate(evaluators, 1):
        order = items[:]
        random.Random(seed + n).shuffle(order)  # different order for each evaluator
        with open(os.path.join(outdir, f"scores_{name}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=SHOWN + SCORES + EXTRA, extrasaction="ignore")
            w.writeheader()
            w.writerows(order)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--positions", default="positions.csv")
    ap.add_argument("--explanations", default="explanations.jsonl")
    ap.add_argument("--evaluators", nargs="+", default=["A", "B"])
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    make_sheets(list(csv.DictReader(open(args.positions))),
                [json.loads(line) for line in open(args.explanations)], args.evaluators, args.seed)
    print("Send each evaluator only their scores_*.csv. Keep key_PRIVATE.csv to yourself.")


if __name__ == "__main__":
    main()
