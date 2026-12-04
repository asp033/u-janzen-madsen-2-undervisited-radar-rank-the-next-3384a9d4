#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to pass 100k visits
in the 30 days after a snapshot.

Method (all from first principles, stdlib only):
  1. Clean one-day spikes out of each game's 14 daily counts: a day more
     than 5x the median of the days before it is a spike; the spike day and
     its decaying tail are replaced by that pre-spike baseline.
  2. Fit a recent-weighted log-linear trend to the cleaned series to get a
     daily growth rate. Brand-new games (4 or fewer nonzero days) have no
     trustworthy slope, so they use a prior growth rate instead; other games
     shrink toward that prior according to how much history they have.
     Growth is capped, because exponential extrapolation explodes otherwise.
  3. Adjust growth by staying power: a high favorite rate and long sessions
     lift it, a low favorite rate and short sessions drag it down.
  4. Project 30 days forward from the mean of the last 3 days and rank
     eligible games (visits < 25,000) by projected total visits.
  5. Classify the week from the platform drift: the median, over established
     games (>= 25,000 visits), of second-half / first-half daily visits.
     A collapsing drift means a no-breakout week -> output an empty list.
     A surging drift means a viral week -> up to 10 picks. Otherwise a
     quiet/normal week -> at most 3 picks, since listing extra games only
     dilutes the score.

Deterministic: no randomness anywhere. Fast: a few hundred games, pure
arithmetic, far inside the 2-second cap.
"""

import json
import math
import os
import sys

ELIGIBLE_MAX = 25000
TARGET = 100000
HORIZON = 30
PRIOR_GROWTH = 0.05
GROWTH_CAP = 0.15
SPIKE_FACTOR = 5.0
TAIL_FACTOR = 2.0
DRIFT_EMPTY = 0.89
DRIFT_VIRAL = 1.15


def median(values):
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return 1.0
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def clean_spikes(daily):
    """Replace a one-day spike and its decaying tail with the pre-spike
    baseline median. A genuine launch is untouched: its early days have no
    baseline to exceed, and a steady climb never trips the 5x rule."""
    series = list(daily)
    n = len(series)
    for i in range(n):
        before = series[:i]
        if len(before) < 3:
            # Too little baseline to call anything a spike: a genuine
            # launch's second day can be several times its first.
            continue
        base = median(before)
        if base > 0 and series[i] > SPIKE_FACTOR * base:
            j = i
            while j < n and series[j] > TAIL_FACTOR * base:
                series[j] = base
                j += 1
            break
    return series


def log_trend(series):
    """Recent-weighted least-squares slope of log daily visits."""
    points = [(i, math.log(v)) for i, v in enumerate(series) if v > 0]
    if len(points) < 3:
        return 0.0
    weights = [1.0 + 0.25 * i for i, _ in points]
    total_w = sum(weights)
    mean_x = sum(w * x for w, (x, _) in zip(weights, points)) / total_w
    mean_y = sum(w * y for w, (_, y) in zip(weights, points)) / total_w
    num = sum(w * (x - mean_x) * (y - mean_y)
              for w, (x, y) in zip(weights, points))
    den = sum(w * (x - mean_x) ** 2 for w, (x, _) in zip(weights, points))
    if den == 0:
        return 0.0
    return num / den


def project_total(game):
    """Projected visits 30 days after the snapshot for one game."""
    series = clean_spikes(game["daily_visits"])
    nonzero_days = sum(1 for v in series if v > 0)
    if nonzero_days <= 4:
        # A launch with only a few days of history: trust the prior, not a
        # slope fitted to two or three noisy points.
        growth = PRIOR_GROWTH
    else:
        slope = log_trend(series)
        shrink = nonzero_days / (nonzero_days + 8.0)
        if slope > 0:
            growth = shrink * slope + (1.0 - shrink) * PRIOR_GROWTH
        else:
            growth = slope
    growth = max(-0.05, min(GROWTH_CAP, growth))

    visits = game["visits"]
    fav_rate = game["favorites"] / visits if visits > 0 else 0.0
    session = game["avg_session_min"]
    multiplier = 1.0
    if fav_rate > 0.08:
        multiplier += 0.25
    elif fav_rate < 0.02:
        multiplier -= 0.25
    if session >= 9:
        multiplier += 0.15
    elif session < 4:
        multiplier -= 0.20
    growth = max(-0.02, min(GROWTH_CAP, growth * multiplier))

    recent = series[-3:] if len(series) >= 3 else series
    base = sum(recent) / len(recent) if recent else 0.0
    if base <= 0:
        return float(visits)
    if growth <= 0:
        extra = base * HORIZON
    else:
        extra = base * (((1.0 + growth) ** HORIZON - 1.0) / growth)
    return visits + extra


def week_drift(games):
    """Median second-half / first-half daily-visits ratio over the
    established games. Viral weeks lift the whole platform; dead weeks
    drag even the big games down."""
    ratios = []
    for game in games:
        if game["visits"] < ELIGIBLE_MAX:
            continue
        daily = game["daily_visits"]
        half = len(daily) // 2
        first = sum(daily[:half])
        second = sum(daily[half:])
        if first > 0:
            ratios.append(second / first)
    return median(ratios)


def rank(snapshot):
    games = snapshot.get("games", [])
    drift = week_drift(games)
    if drift < DRIFT_EMPTY:
        return []
    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_MAX:
            continue
        scored.append((project_total(game), game["id"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    if drift >= DRIFT_VIRAL:
        limit = 10
    else:
        limit = 3
    return [game_id for _, game_id in scored[:limit]]


def find_input(argv):
    for arg in argv[1:]:
        if arg.endswith(".in"):
            return arg
    candidates = []
    input_dir = "/input"
    if os.path.isdir(input_dir):
        candidates = sorted(f for f in os.listdir(input_dir)
                            if f.endswith(".in"))
    if len(candidates) == 1:
        return os.path.join(input_dir, candidates[0])
    if candidates:
        return os.path.join(input_dir, candidates[0])
    return None


def find_output(argv, input_path):
    for arg in argv[1:]:
        if arg.endswith(".out"):
            return arg
    name = os.path.basename(input_path or "answer.in")
    if name.endswith(".in"):
        name = name[:-3]
    return os.path.join("/output", name + ".out")


def main(argv):
    input_path = find_input(argv)
    if input_path is None:
        return 1
    with open(input_path, "r", encoding="utf-8") as handle:
        snapshot = json.load(handle)
    ranked = rank(snapshot)
    output_path = find_output(argv, input_path)
    parent = os.path.dirname(output_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    payload = json.dumps({"ranked": ranked}, ensure_ascii=False)
    with open(output_path, "w", encoding="utf-8") as handle:
        handle.write(payload + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
