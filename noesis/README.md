# NOESIS

Experiments with human chess move prediction and offline analysis of completed games. The evaluation asks whether the played move appears among the model's first or first three choices.

## Read the pipeline

1. noesis_train_v6.py selects completed games, groups player samples by rating, and trains a ranking model.
2. noesis_arena_v9.py evaluates local policies. Studio12 contains a local interface and a completed-game memory module.
3. v12/noesis_v12.py is a separate CLI experiment expecting a compatible NOESIS_CHAT.zip containing numeric weights.

Install dependencies in a clean environment and inspect the training options:

```sh
python -m pip install -r requirements.txt
python noesis_train_v6.py --help
```

To train, supply a SQLite database with games(id, pgn) and samples(id, color, player, band). Game IDs must match PGN Site tags. Example for a prepared dataset:

```sh
python noesis_train_v6.py --db database/stream_v6.sqlite --bands 1500-1999 --stats
```

Only use completed games you have permission to study. Stockfish, game records and model weights are not bundled. Use only locally trained, trusted joblib files. Training, engine and Studio runs require those external resources. Use this project for offline research and practice.
