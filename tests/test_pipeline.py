import csv, io, json
import chess, chess.pgn, pytest
from chessai import analyze, core, explain, sheets


def test_win_percent():
    assert core.win_percent(0) == 50
    assert core.win_percent(300) == pytest.approx(100 - core.win_percent(-300))
    assert core.win_percent(100000) == core.win_percent(1000)


@pytest.mark.parametrize("loss,label", [(4.9, "ok"), (5, "inaccuracy"), (10, "mistake"), (15, "blunder")])
def test_labels(loss, label):
    assert core.label_loss(loss) == label


@pytest.mark.parametrize("fen,phase", [
    ("4k3/8/8/8/8/8/8/4K3 w - - 0 10", "opening"),
    ("4k3/8/8/8/8/8/8/4K3 w - - 0 11", "endgame"),
    ("3qk3/8/8/8/8/8/8/3QK3 w - - 0 40", "middlegame"),
    ("r3k3/8/8/8/8/8/8/RBN1K3 w - - 0 30", "middlegame"),   # 16 points
    ("r3k3/8/8/8/8/8/8/R3KB2 w - - 0 30", "endgame"),       # 13 points
])
def test_phase(fen, phase):
    assert core.game_phase(chess.Board(fen)) == phase


def test_eligibility():
    h = {"Event": "Rated Rapid game", "WhiteElo": "900", "BlackElo": "1500"}
    assert core.game_is_eligible(h, 600, 1200) == {chess.WHITE}
    assert not core.game_is_eligible({**h, "Event": "Rated Blitz game"}, 600, 1200)
    assert not core.game_is_eligible({**h, "BlackTitle": "BOT"}, 600, 1200)


ROW = {"position_id": "P001", "phase": "endgame", "history": "1.e4", "fen": "FEN", "side": "Black",
       "move": "e5", "best_move": "SECRET", "best_line": "SECRET"}


def test_prompt_hides_engine_and_phase():
    text = explain.build_prompt(open("prompt.txt").read(), ROW)
    assert "SECRET" not in text and "endgame" not in text and "e5" in text


def test_resume_and_blinding(tmp_path):
    cfg = {"models": [{"label": "modelx", "provider": "mock", "model": "m"}], "generation": {"max_tokens": 10}}
    out = tmp_path / "e.jsonl"
    for _ in range(2):
        explain.run(cfg, [ROW], "{move}{history}{fen}{side}", str(out))
    records = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(records) == 1
    sheets.make_sheets([ROW], records, ["A"], 1, str(tmp_path))
    header = next(csv.reader(open(tmp_path / "scores_A.csv")))
    assert "model" not in header and "phase" not in header
    assert "best_move" not in header and "best_line" not in header
    assert "modelx" not in (tmp_path / "scores_A.csv").read_text()
    with pytest.raises(SystemExit):
        sheets.make_sheets([ROW], records, ["A"], 1, str(tmp_path))


def test_kappa():
    assert analyze.weighted_kappa([0, 1, 2], [0, 1, 2]) == 1
    assert analyze.weighted_kappa([0, 2], [2, 0]) == -1


def test_na_scores(tmp_path):
    p = tmp_path / "s.csv"
    p.write_text("item_id,core,tactical,strategic,completeness\nE1,2,2,NA,1\n")
    assert analyze.load_scores([str(p)]).score_pct.iloc[0] == pytest.approx(500 / 6)
