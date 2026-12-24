# Chess AI Research

Research project investigating the accuracy of AI-generated explanations
of mistakes made by beginner-level chess players.

## Requirements

- Python 3.10 or newer
- Stockfish chess engine
- Python packages listed in requirements.txt
- API keys for the AI providers you use

## Installation

Create and activate a virtual environment:

Windows:
    python -m venv .venv
    .venv\\Scripts\\activate

Mac/Linux:
    python -m venv .venv
    source .venv/bin/activate

Install dependencies:

    pip install -r requirements.txt

## Configure Stockfish

Edit config.json and set engine.path to the location of your Stockfish executable.

## Experiment workflow

1. Select positions from a PGN game database:

    python -m chessai.select games.pgn --config config.json --out positions.csv

2. Generate AI explanations:

    python -m chessai.explain --config config.json --positions positions.csv --prompt prompt.txt --out explanations.jsonl

3. Create blinded evaluator sheets:

    python -m chessai.sheets --positions positions.csv --explanations explanations.jsonl --evaluators A B

4. After evaluators complete their score sheets, analyze results:

    python -m chessai.analyze scores_A.csv scores_B.csv --key key_PRIVATE.csv

Keep key_PRIVATE.csv confidential. Give evaluators only their own score sheets.

## Tests

Run:

    python -m pytest -q

## Reproducibility

Record the model IDs, model versions, prompt, configuration, Stockfish version,
engine depth, and date of each experiment.

Do not publish API keys, private evaluator sheets, or identifying player information.
