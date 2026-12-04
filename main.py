"""Undervisited Radar: rank the Roblox games most likely to pass 100k visits
in the next 30 days.

Model (fitted on the 12 public practice snapshots, kept deliberately simple
so it generalises to unseen weeks from the same simulation):

1. Clean each game's 14 daily counts: a single day far above the median of
   the days before it is a one-day spike, and the days after it are its
   fading tail, so the spike day and everything after it are replaced by
   the pre-spike baseline.  A genuine launch (zeros before the first real
   day) is never treated as a spike.
2. Fit a recency-weighted log-linear trend to the cleaned counts.  The
   slope is the daily growth rate, capped, and shrunk towards a prior
   growth rate when the game has only a few non-zero days (new launches
   have noisy slopes).  Staying power (favorites share, session length)
   scales the growth rate: a growing game people keep and play long is
   more likely to keep growing.
3. Project the next 30 days exponentially from the recent (cleaned) level
   and divide by the visits still needed to reach 100k.  That ratio is
   the breakout score; games are ranked by it.
4. The week itself matters.  The total daily visits of the established
   games (25k+ visits) drift up in viral weeks, are flat in normal/quiet
   weeks and drift down in weeks where nothing breaks out, so:
   - drift below 0.93 -> output an empty list (a no-breakout week);
   - drift at/above 1.18 -> output up to 10 picks (a viral week);
   - otherwise -> output up to 3 picks (a quiet/normal week: the nDCG
     denominator grows with every extra pick, so short lists win).
   Picks whose score is below 0.25 are dropped as well.

Deterministic, standard library only.  Usage: python3 main.py [input] [output]
- input defaults to the single *.in file under /input;
- output defaults to /output/<same id>.out.
"""

import json
import math
import os
import statistics
import sys

TARGET = 100000
ELIGIBLE_MAX = 25000
MAX_PICKS = 10

# Week-type drift cutoffs (ratio of the established games' daily visits,
# mean of the last 3 days over mean of the first 3 days).
DRIFT_EMPTY = 0.93
DRIFT_VIRAL = 1.18
K_MID = 3
MIN_SCORE = 0.25

# Growth-model constants.
SPIKE_MULT = 5.0      # a day > 5x the median of earlier days is a spike
GROWTH_CAP = 0.12     # max daily log-growth rate used in the projection
NEW_GROWTH = 0.05     # prior daily growth rate for very new games
SHRINK_N = 6          # shrink the fitted slope below this many nonzero days
SHRINK_K = 1.0        # shrinkage strength
FAV_W = 0.3           # weight of the favorites share in the quality factor
SESS_W = 0.3          # weight of the session length in the quality factor
HORIZON = 30          # days to project forward


def clean_series(daily):
    """Replace a one-day spike and its fading tail by the pre-spike level.

    The first day that is far above the median of the non-zero days before
    it (with at least three such days, so real launches are untouched)
    starts the spike; every day from there on is set to that median.
    """
    days = list(daily)
    for i, value in enumerate(days):
        before = [v for v in days[:i] if v > 0]
        if len(before) >= 3 and value > SPIKE_MULT * statistics.median(before):
            base = statistics.median(before)
            return [v if j < i else base for j, v in enumerate(days)]
    return days


def log_slope(days):
    """Recency-weighted log-linear slope of the (cleaned) daily counts."""
    pts = [(i, math.log(v)) for i, v in enumerate(days) if v > 0]
    if len(pts) >= 3:
        weights = [1.0 + (1.0 if i >= len(days) - 7 else 0.0) for i, _ in pts]
        total = sum(weights)
        mx = sum(w * p[0] for w, p in zip(weights, pts)) / total
        my = sum(w * p[1] for w, p in zip(weights, pts)) / total
        den = sum(w * (p[0] - mx) ** 2 for w, p in zip(weights, pts))
        if den <= 0:
            return 0.0
        return sum(w * (p[0] - mx) * (p[1] - my)
                   for w, p in zip(weights, pts)) / den
    if len(pts) == 2:
        return (pts[1][1] - pts[0][1]) / max(1, pts[1][0] - pts[0][0])
    return 0.0


def score_game(game):
    """Projected 30-day visits divided by the visits still needed."""
    raw = game["daily_visits"]
    days = clean_series(raw)
    level = sum(days[-3:]) / 3.0
    if level <= 0:
        return 0.0
    slope = log_slope(days)
    slope = max(0.0, min(GROWTH_CAP, slope))
    n_nonzero = sum(1 for v in raw if v > 0)
    if n_nonzero < 3:
        slope = NEW_GROWTH
    elif n_nonzero < SHRINK_N:
        w = n_nonzero / (n_nonzero + SHRINK_K)
        slope = w * slope + (1.0 - w) * NEW_GROWTH
    # Staying power: favorites share and session length, each relative to
    # a typical value, clipped so neither can dominate the score.
    fav = game["favorites"] / max(1, game["visits"])
    sess = game["avg_session_min"]
    quality = ((min(fav, 0.15) / 0.06) ** FAV_W
               * (min(sess, 30.0) / 15.0) ** SESS_W)
    quality = max(0.5, min(2.0, quality))
    growth = slope * (0.7 + 0.3 * quality)
    if growth > 0.005:
        projected = level * ((1.0 + growth) ** HORIZON - 1.0) / growth
    else:
        projected = level * HORIZON
    return projected / max(1, TARGET - game["visits"])


def week_drift(games):
    """Platform drift from the established games' daily totals."""
    big = [g for g in games if g["visits"] >= ELIGIBLE_MAX]
    if not big:
        return 1.0
    totals = [sum(g["daily_visits"][i] for g in big)
              for i in range(len(big[0]["daily_visits"]))]
    early = sum(totals[:3])
    late = sum(totals[-3:])
    return late / max(1, early)


def rank(snapshot):
    games = snapshot.get("games") or []
    if not games:
        return []
    drift = week_drift(games)
    if drift < DRIFT_EMPTY:
        return []
    limit = MAX_PICKS if drift >= DRIFT_VIRAL else K_MID
    scored = sorted(
        ((score_game(g), g["id"]) for g in games
         if g["visits"] < ELIGIBLE_MAX),
        key=lambda t: (-t[0], t[1]),
    )
    return [gid for s, gid in scored[:limit] if s >= MIN_SCORE]


def find_input(argv):
    if len(argv) > 1:
        return argv[1]
    names = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
    if len(names) != 1:
        raise SystemExit("expected exactly one .in file under /input")
    return os.path.join("/input", names[0])


def find_output(argv, in_path):
    if len(argv) > 2:
        return argv[2]
    stem = os.path.splitext(os.path.basename(in_path))[0]
    return os.path.join("/output", stem + ".out")


def main(argv):
    in_path = find_input(argv)
    out_path = find_output(argv, in_path)
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    answer = {"ranked": rank(snapshot)}
    out_dir = os.path.dirname(out_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(answer) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
