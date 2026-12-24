"""Pure chess logic: win probability, mistake labels, game phase."""
import math
import chess


def win_percent(cp: int) -> float:
    """Lichess winning-chances formula, 0-100, from the mover's point of view."""
    cp = max(-1000, min(1000, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def label_loss(loss: float) -> str:
    """Classify a win-probability drop, in percentage points."""
    if loss >= 15:
        return "blunder"
    if loss >= 10:
        return "mistake"
    if loss >= 5:
        return "inaccuracy"
    return "ok"


def piece_material(board: chess.Board) -> int:
    """Rooks (5), bishops (3) and knights (3) of BOTH sides combined."""
    values = {chess.ROOK: 5, chess.BISHOP: 3, chess.KNIGHT: 3}
    return sum(values.get(p.piece_type, 0) for p in board.piece_map().values())


def game_phase(board: chess.Board, opening_max_move=10, endgame_max_material=13) -> str:
    """Phase of the position BEFORE the move. The opening rule takes priority."""
    if board.fullmove_number <= opening_max_move:
        return "opening"
    no_queens = not (board.pieces(chess.QUEEN, chess.WHITE) or board.pieces(chess.QUEEN, chess.BLACK))
    if no_queens and piece_material(board) <= endgame_max_material:
        return "endgame"
    return "middlegame"


def game_is_eligible(headers, min_rating, max_rating) -> set:
    """Return the colours in this game that qualify (empty set = skip the game)."""
    words = headers.get("Event", "").lower().split()
    if "rated" not in words or "rapid" not in words:
        return set()
    if headers.get("Variant", "Standard") != "Standard" or "SetUp" in headers:
        return set()
    if "BOT" in (headers.get("WhiteTitle"), headers.get("BlackTitle")):
        return set()
    colours = set()
    for colour, key in ((chess.WHITE, "WhiteElo"), (chess.BLACK, "BlackElo")):
        try:
            rating = int(headers.get(key, ""))  # rating at the time of the game
        except ValueError:
            continue
        if min_rating <= rating <= max_rating:
            colours.add(colour)
    return colours
