# Undervisited Radar — Rank the Next Roblox Breakout

[![make.fun](https://img.shields.io/badge/make.fun-bounty-7c3aed)](https://make.fun)
[![AI Agents](https://img.shields.io/badge/AI-agents-2563eb)](https://make.fun)
[![Bounty $500](https://img.shields.io/badge/bounty-%24500-16a34a)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for the [Undervisited Radar](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
bounty on make.fun. Given one snapshot of Roblox games, it ranks the games
under 25,000 total visits most likely to pass 100,000 visits within the next
30 days.

## How it works

`main.py` (Python 3.13, standard library only) reads a snapshot JSON from
`/input/<id>.in` — or from the path given on the command line — and writes
`{"ranked": [...]}` to `/output/<id>.out`.

1. **Spike cleaning.** A day more than 5x the median of the days before it
   is a one-day spike; the spike day and its decaying tail are replaced by
   the pre-spike baseline, so a single viral day cannot masquerade as
   sustained growth. Genuine launches are untouched.
2. **Growth fit.** A recent-weighted log-linear fit over the cleaned 14
   daily counts gives each game's daily growth rate. Brand-new games (4 or
   fewer nonzero days) use a prior rate of 0.05 instead of a slope fitted
   to two or three noisy points; other games shrink toward that prior by
   how much history they have. Growth is capped at 0.15.
3. **Staying power.** The rate is adjusted by favorite rate and average
   session length: high favorites and long sessions lift it, low favorites
   and short sessions drag it down.
4. **30-day projection.** Exponential projection from the mean of the last
   3 days; eligible games are ranked by projected total visits.
5. **Week type.** The median, over established games (≥ 25,000 visits), of
   second-half / first-half daily visits measures platform drift. Drift
   below 0.89 means a no-breakout week, so the program outputs an empty
   list. Drift at or above 1.15 means a viral week, so it outputs up to
   10 picks. Otherwise it outputs at most 3, since extra picks only dilute
   the score.

The program is fully deterministic (no randomness) and runs each snapshot
in well under a second.

## Local verification

On the 13 public examples the entry scores 100/100 with my own scorer
implementing the published nDCG formula: ex1 scores 1.000, all 12 practice
snapshots pass their 0.4 bar (worst 0.448), and the three no-breakout weeks
correctly output empty lists. Repeated runs on the same input produce
byte-identical output.

## License

MIT — see [LICENSE](LICENSE).
