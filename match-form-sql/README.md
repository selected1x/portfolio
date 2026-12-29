# Does a team's form depend on the window?

A small standalone Python and SQLite example inspired by MatchLab. All ten scores are fictional. This is a portfolio exercise prepared with AI assistance. It contains no MatchLab source code or third-party datasets.

## Run with Python 3.9 or newer

From this folder on Windows, run:

```powershell
py form.py
py -m unittest -v
```

On macOS or Linux, replace `py` with `python3`. No packages or API keys are required.

| Most recent games | Points | Points per game |
| ---: | ---: | ---: |
| 5 | 13 | 2.60 |
| 10 | 15 | 1.50 |

The latest five games contributed 13 of 15 points. The two windows overlap. For a comparison of independent periods, use the first five games (2 points) against the last five (13 points). This example does not account for opponent strength or predict future results.

## Input and checks

Each tuple contains a unique chronological game number, goals scored and goals conceded for one team. Only include completed league fixtures. A win earns three points, a draw one, a loss zero. SQLite sorts before limiting rows. An incomplete window raises an error. Tests cover shuffled order, duplicate IDs, invalid scores and window size.
