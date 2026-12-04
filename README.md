# Undervisited Radar

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/asp033/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/asp033/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster that reads one snapshot of Roblox game records and ranks the
under-25,000-visit games most likely to pass 100,000 visits within the next
30 days. Python 3.13, standard library only, deterministic.

## How it works

1. **Spike cleaning** — a single day far above the median of the days
   before it is a one-day spike; the spike day and its fading tail are
   replaced by the pre-spike baseline. Real launches (zeros before the
   first real day) are never treated as spikes.
2. **Growth fit** — a recency-weighted log-linear trend over the cleaned
   14 daily counts gives the daily growth rate, capped and shrunk towards
   a prior rate for very new games. Favorites share and session length
   scale the growth rate: games people keep and play long are more likely
   to keep growing.
3. **30-day projection** — the recent level is projected forward
   exponentially and divided by the visits still needed to reach 100,000.
   That ratio is the breakout score.
4. **Week type** — the drift of the established games' (25k+ visits)
   daily totals classifies the week: drifting down means a no-breakout
   week (output an empty list), drifting up strongly means a viral week
   (up to 10 picks), otherwise a quiet/normal week (up to 3 picks, since
   every extra pick grows the nDCG denominator).

## Usage

```sh
python3 main.py <snapshot.in> <answer.out>
```

With no arguments it reads the single `*.in` file under `/input` and writes
`/output/<same id>.out`, as the grader runs it.

## Local results (public examples)

All 13 public examples pass the kit checker: ex1 scores 1.0000, the 12
practice snapshots score 0.4693–1.0000 (bar 0.4 each), including an empty
list on all three no-breakout weeks — 100/100 practice points.
