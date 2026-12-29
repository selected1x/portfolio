"""Calculate rolling league points from one team's completed matches."""
import sqlite3

SCHEMA = """
CREATE TABLE matches (
    game INTEGER PRIMARY KEY CHECK(game > 0),
    scored INTEGER NOT NULL CHECK(scored >= 0 AND typeof(scored)='integer'),
    conceded INTEGER NOT NULL CHECK(conceded >= 0 AND typeof(conceded)='integer')
)
"""
QUERY = """
WITH recent AS (
    SELECT CASE WHEN scored > conceded THEN 3
                WHEN scored = conceded THEN 1 ELSE 0 END AS points
    FROM matches ORDER BY game DESC LIMIT ?
)
SELECT count(*), sum(points), round(avg(points), 2) FROM recent
"""
# Fictional scores, in chronological order. Higher game numbers are newer.
EXAMPLE = [(1, 0, 2), (2, 1, 1), (3, 0, 1), (4, 0, 0), (5, 1, 3),
           (6, 2, 0), (7, 2, 2), (8, 1, 0), (9, 3, 2), (10, 2, 1)]


def form(rows, window):
    """Return (games played, total points, points per game) for a full window."""
    if type(window) is not int or window < 1:
        raise ValueError("Window must be a positive integer")
    db = sqlite3.connect(":memory:")
    try:
        db.execute(SCHEMA)
        db.executemany("INSERT INTO matches VALUES (?, ?, ?)", rows)
        result = db.execute(QUERY, (window,)).fetchone()
        if result[0] < window:
            raise ValueError("Not enough completed matches")
        return result
    finally:
        db.close()


if __name__ == "__main__":
    for n in (5, 10):
        games, points, average = form(EXAMPLE, n)
        print(f"{games} games | {points} points | {average:.2f} points per game")
