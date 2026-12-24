# Scoring guide

Before reading a response, analyze the position in Stockfish and write
down the 1-3 key ideas a good explanation needs.

## Scores (0, 1, 2 or NA)
| Column | 2 | 1 | 0 |
|---|---|---|---|
| core | Names the real main problem | Partly right or vague | Wrong or missing |
| tactical | All tactical claims correct | Minor error, main point holds | Illegal move or false threat that matters |
| strategic | Positional claims correct and relevant | Generic or partly wrong | Mostly wrong |
| completeness | All 4 requested parts, usefully answered | 1 part missing or empty | 2+ missing or empty |

Use NA only for tactical or strategic when the response makes no such claim.

## Claims
A claim is one statement you can check on the board.
"The knight on f3 is undefended and Black can win it" = 2 claims.
- claims_total: number of checkable claims
- claims_correct: number that are true
Skip pure advice ("always develop your pieces").

## Concepts
- concepts_total: number of key ideas you wrote down
- concepts_found: how many the response mentions correctly

## Error types (in notes, one per false claim)
- ILLEGAL: impossible move or line
- LOCATION: wrong piece or square
- THREAT: invented or missed threat
- REASON: facts right, conclusion wrong
- OTHER: describe it
Example: "LOCATION, THREAT, THREAT"

## Rules
- Score alone. Don't discuss until both scorers finish.
- Don't guess which model wrote a response.
