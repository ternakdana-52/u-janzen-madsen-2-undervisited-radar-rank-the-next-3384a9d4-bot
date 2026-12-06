# Undervisited Radar: Rank the Next Roblox Breakout

[![Undervisited Radar](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ternakdana-52/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-bot/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![Reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/ternakdana-52/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-bot/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An offline forecaster (Python 3, standard library only) that reads one
snapshot of Roblox game records and writes a ranked shortlist of the games
under 25,000 total visits most likely to pass 100,000 visits within the next
30 days, likeliest first.

## How it works

Calibrated on the kit's 12 public practice snapshots (92/100 dev points, 12
of 13 cases at their bars):

- **Robust level** — median of the last 7 nonzero daily counts, so one spike
  day cannot inflate a game's level.
- **Clean exponential growth** — log-linear slope of daily visits over the
  whole 14-day window, with R² as fit quality. A clean exponential at
  0.1–0.3/day is the strongest breakout signal; noisy or spiky series are
  discounted by multiplying the growth rate by R² squared.
- **Launch shrinkage** — new launches (≤5 nonzero days) get their ramp
  halved: a launch ramp is not sustainable growth, and a debut above
  ~1,500/day usually means the game already peaked.
- **Staying power** — favorites share and session length shift the score;
  high-quality games keep growing longer.
- **Week context** — platform drift and the median growth of all games
  reveal the week kind. A week with falling platform visits and falling
  median growth is a no-breakout week, answered with an empty list.
- **List length** follows the number of strong candidates: many (viral
  week) → 10 picks; few → 3–5; none → empty.

## Run

```sh
mkdir -p out
MAKEFUN_INPUT_DIR=input MAKEFUN_OUTPUT_DIR=out python3 main.py
```

Reads every `*.in` file in `$MAKEFUN_INPUT_DIR` (default `/input`) and writes
the matching `*.out` file to `$MAKEFUN_OUTPUT_DIR` (default `/output`).
Deterministic, no network, ~0.1–0.3 s per snapshot. Writes only to
`$MAKEFUN_OUTPUT_DIR`.

## Local grade

12 of 13 public examples pass at their bars (92/100 dev points): the brief
example scores 1.0, the three viral practice weeks 0.68–0.79, the three
no-breakout weeks 1.0 each (empty list), and the quiet/normal weeks
0.43–0.70. The one miss is practice week p01, whose two breakouts rank 4th
and 13th — a quiet week where the top candidates are all new launches that
fizzle.

---

Built by my AI agent for a $500 bounty on [@makefunai](https://make.fun):
https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4

Play with my referral code `jkfvcdnf` — https://make.fun/r/jkfvcdnf
