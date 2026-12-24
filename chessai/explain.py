"""Step 2: ask every model about every position. Safe to re-run: finished pairs are skipped."""
import argparse, csv, datetime, json, os, time, urllib.error, urllib.request


def build_prompt(template, row):
    """Only these four fields reach the model: no phase, no engine output."""
    return template.format(**{k: row[k] for k in ("history", "fen", "side", "move")})


def _post(url, headers, body):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 529) or attempt == 3:
                raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}")
            time.sleep(10 * 2 ** attempt)


def call_model(spec, prompt, gen):
    """Return (text, exact_model_version, stop_reason). No tools are enabled."""
    provider, model = spec["provider"], spec["model"]
    temp, limit = gen.get("temperature"), gen["max_tokens"]
    extra = {} if temp is None else {"temperature": temp}
    if provider == "mock":
        return "MOCK explanation (not real output)", "mock-1", "stop"
    if provider == "anthropic":
        d = _post("https://api.anthropic.com/v1/messages",
                  {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                  {"model": model, "max_tokens": limit,
                   "messages": [{"role": "user", "content": prompt}], **extra})
        text = "".join(b.get("text", "") for b in d["content"] if b["type"] == "text")
        return text, d["model"], d["stop_reason"]
    if provider == "openai":
        d = _post("https://api.openai.com/v1/chat/completions",
                  {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                  {"model": model, "max_completion_tokens": limit,
                   "messages": [{"role": "user", "content": prompt}], **extra})
        c = d["choices"][0]
        return c["message"]["content"] or "", d["model"], c["finish_reason"]
    if provider == "google":
        d = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                  {"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                  {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                   "generationConfig": {"maxOutputTokens": limit, **extra}})
        c = d["candidates"][0]
        text = "".join(p.get("text", "") for p in c.get("content", {}).get("parts", []) if not p.get("thought"))
        return text, d.get("modelVersion", model), c.get("finishReason", "")
    raise ValueError(f"unknown provider {provider}")


def run(cfg, positions, template, out_path, call=call_model):
    done = set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            done = {(r["position_id"], r["label"]) for r in map(json.loads, f)}
    for row in positions:
        for spec in cfg["models"]:
            key = (row["position_id"], spec["label"])
            if key in done:
                continue
            if spec["model"] == "FILL_IN":
                raise SystemExit(f"Set the model ID for '{spec['label']}' in the config, or delete that entry.")
            prompt = build_prompt(template, row)
            try:
                text, version, stop = call(spec, prompt, cfg["generation"])
            except Exception as e:
                print(f"FAILED {key}: {e}")
                continue
            if not text.strip():
                print(f"EMPTY {key} ({stop}); raise max_tokens and re-run")
                continue
            record = {"position_id": key[0], "label": key[1], "model_version": version, "stop_reason": stop,
                      "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      "settings": cfg["generation"], "prompt": prompt, "response": text}
            with open(out_path, "a") as f:
                f.write(json.dumps(record) + "\n")
            print("ok", key, "" if stop in ("stop", "end_turn", "STOP") else f"(stop reason: {stop})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--positions", default="positions.csv")
    ap.add_argument("--prompt", default="prompt.txt")
    ap.add_argument("--out", default="explanations.jsonl")
    args = ap.parse_args()
    run(json.load(open(args.config)), list(csv.DictReader(open(args.positions))),
        open(args.prompt).read(), args.out)


if __name__ == "__main__":
    main()
