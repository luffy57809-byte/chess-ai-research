"""Step 1: PGN -> positions.csv (one mistake per game, one per player, balanced by phase)."""
import argparse, csv, hashlib, io, json, random, shutil
import chess, chess.engine, chess.pgn
from . import core

PHASES = ("opening", "middlegame", "endgame")


def open_pgn(path):
    if path.endswith(".zst"):
        import zstandard
        raw = zstandard.ZstdDecompressor(max_window_size=2**31).stream_reader(open(path, "rb"))
        return io.TextIOWrapper(raw, encoding="utf-8", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def anonymise(name):
    return hashlib.sha256(name.encode()).hexdigest()[:10]


def find_mistakes(game, colours, engine, limit, cfg):
    """Every qualifying mistake by an eligible player in one game."""
    board = game.board()
    history, found, before = [], [], None
    for move in game.mainline_moves():
        mover = board.turn
        san = board.san(move)
        if mover in colours:
            if before is None:
                before = engine.analyse(board, limit, game=game)
            best = before["pv"][0]
        board.push(move)
        after = None
        if mover in colours:
            if board.is_checkmate():
                after_cp = 1000
            elif board.is_game_over():
                after_cp = 0
            else:
                after = engine.analyse(board, limit, game=game)
                after_cp = after["score"].pov(mover).score(mate_score=100000)
            best_cp = before["score"].pov(mover).score(mate_score=100000)
            loss = core.win_percent(best_cp) - core.win_percent(after_cp)
            if move != best and loss >= cfg["selection"]["min_winprob_loss"]:
                board.pop()
                found.append({
                    "phase": core.game_phase(board, **cfg["phase"]),
                    "fen": board.fen(),
                    "side": "White" if mover else "Black",
                    "history": " ".join(history) or "(none)",
                    "move": san,
                    "best_move": board.san(best),
                    "best_line": board.variation_san(before["pv"][:6]),
                    "winprob_loss": round(loss, 1),
                    "severity": core.label_loss(loss),
                    "material": core.piece_material(board),
                    "colour": mover,
                })
                board.push(move)
        history.append(f"{board.fullmove_number}.{san}" if mover else san)
        before = after  # reuse this analysis for the next move
    return found


def phases_in(game, cfg):
    """Which phases a game passes through (no engine needed)."""
    board, seen = game.board(), set()
    for move in game.mainline_moves():
        seen.add(core.game_phase(board, **cfg["phase"]))
        board.push(move)
    return seen


def build_pool(pgn_path, cfg, engine):
    sel = cfg["selection"]
    rng = random.Random(cfg["seed"])
    limit = chess.engine.Limit(depth=cfg["engine"]["depth"])
    target = sel["positions_per_phase"] * sel["pool_factor"]
    pool = {p: [] for p in PHASES}
    players = set()
    with open_pgn(pgn_path) as handle:
        for n in range(sel["max_games_scanned"]):
            if all(len(v) >= target for v in pool.values()):
                break
            game = chess.pgn.read_game(handle)
            if game is None:
                break
            colours = core.game_is_eligible(game.headers, sel["min_rating"], sel["max_rating"])
            if not colours or game.errors or rng.random() > sel["game_sample_rate"]:
                continue
            names = {chess.WHITE: game.headers.get("White", "?"), chess.BLACK: game.headers.get("Black", "?")}
            colours = {c for c in colours if names[c] not in players}
            if not colours:
                continue
            if not any(len(pool[p]) < target for p in phases_in(game, cfg)):
                continue  # this game cannot fill any open slot
            mistakes = find_mistakes(game, colours, engine, limit, cfg)
            if not mistakes:
                continue
            pick = rng.choice(mistakes)  # chosen before looking at quotas
            colour = pick.pop("colour")
            if len(pool[pick["phase"]]) >= target:
                continue
            players.add(names[colour])
            pick["game_id"] = game.headers.get("Site", f"game{n}").rsplit("/", 1)[-1]
            pick["player_id"] = anonymise(names[colour])
            pick["rating"] = game.headers["WhiteElo" if colour else "BlackElo"]
            pool[pick["phase"]].append(pick)
            print(f"scanned {n + 1}: " + ", ".join(f"{p} {len(v)}/{target}" for p, v in pool.items()))
    return pool


def sample(pool, per_phase, seed):
    rng = random.Random(seed)
    rows = []
    for phase in PHASES:
        items = pool[phase]
        if len(items) < per_phase:
            print(f"WARNING: only {len(items)} {phase} positions (wanted {per_phase})")
        rows += rng.sample(items, min(per_phase, len(items)))
    for i, row in enumerate(rows, 1):
        row["position_id"] = f"P{i:03d}"
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pgn")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--out", default="positions.csv")
    args = ap.parse_args()
    cfg = json.load(open(args.config))
    path = shutil.which(cfg["engine"]["path"]) or cfg["engine"]["path"]
    engine = chess.engine.SimpleEngine.popen_uci(path)
    try:
        engine.configure({"Threads": cfg["engine"]["threads"], "Hash": cfg["engine"]["hash_mb"]})
        print("Engine:", engine.id.get("name"))
        rows = sample(build_pool(args.pgn, cfg, engine), cfg["selection"]["positions_per_phase"], cfg["seed"])
    finally:
        engine.quit()
    if not rows:
        raise SystemExit("No qualifying positions found.")
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["position_id"] + [k for k in rows[0] if k != "position_id"])
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} positions to {args.out}")


if __name__ == "__main__":
    main()
