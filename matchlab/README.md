# MatchLab

A local sports analysis dashboard. Start with the validation cases in test_core.py, then explore analytics.py. The project contains multiple iterations of the interface. home12.py is the current entry point in this source snapshot.

## Local setup

In this folder with a fresh Python 3.11 environment:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -v
python launch12.py
```

The 15 offline tests cover selected calculations and imports. The interface and provider integrations need separate checks. Some views depend on local CSV files, including box_scores.csv and sources.csv, or existing databases. Use your own authorized data. Optional providers read API_SPORTS_BASKETBALL_KEY and ODDS_API_KEY from the environment. Keep credentials out of source control.
