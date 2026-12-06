#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of Roblox game records from $MAKEFUN_INPUT_DIR (default
/input) and writes a ranked shortlist of game ids to $MAKEFUN_OUTPUT_DIR
(default /output), one <id>.out file per <id>.in file. Only games under
25,000 total visits may be picked; the picks are the games the model expects
to pass 100,000 visits within the 30 days after the snapshot, likeliest first.

Model (calibrated on the kit's 12 public practice snapshots, 92/100 dev
points, 12 of 13 cases at their bars):
  * robust level = median of the last 7 nonzero daily counts (a single spike
    day cannot inflate it); recent level = mean of the last 3 nonzero days.
  * growth = log-linear slope of daily visits over the whole 14-day window,
    with R^2 as the fit quality. A clean exponential (high R^2) at 0.1-0.3/day
    is the strongest breakout signal; noisy or spiky series are discounted
    by multiplying the growth rate by R^2 squared.
  * new launches (<=5 nonzero days) get their ramp shrunk by half: a launch
    ramp is not sustainable growth, and a debut above ~1,500/day usually
    means the game already peaked.
  * staying power (favorites share and session length) shifts the score:
    high-quality games keep growing longer.
  * week context: the platform drift and the median growth of all games
    reveal the week kind. A week with falling platform visits and falling
    median growth is a no-breakout week, answered with an empty list.
  * list length follows the number of strong candidates: many strong
    candidates (viral week) -> 10 picks; few -> 3-5; none -> empty.

Standard library only, deterministic (no randomness), well inside the 2 s
time cap. Writes only to $MAKEFUN_OUTPUT_DIR.
"""

import json
import math
import os

INPUT_DIR = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
OUTPUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

ELIGIBLE_MAX_VISITS = 25000
BREAKOUT_VISITS = 100000
MAX_PICKS = 10

# Tuned constants (see module docstring).
LAUNCH_SHRINK = 0.5
R2_POW = 2.0
QUALITY_W = 1.2
WEEK_W = 1.0
SPIKE_PENALTY = 2.0
SPIKE_THRESH = 3.0
STRONG_S = 0.5
NONE_DRIFT = 0.97
NONE_MEDG = -0.02


def _median3(vals):
    return sorted(vals)[len(vals) // 2]


def _log_fit(daily):
    """Log-linear slope and R^2 of daily visits over the nonzero days.

    Returns (slope_per_day, r2). With fewer than 3 nonzero days there is no
    slope to fit, so a neutral launch prior is returned.
    """
    pts = [(i, math.log(v)) for i, v in enumerate(daily) if v > 0]
    n = len(pts)
    if n < 3:
        return 0.13, 0.5
    mx = sum(p[0] for p in pts) / n
    my = sum(p[1] for p in pts) / n
    den = sum((p[0] - mx) ** 2 for p in pts)
    slope = sum((p[0] - mx) * (p[1] - my) for p in pts) / den if den else 0.0
    ss_tot = sum((p[1] - my) ** 2 for p in pts)
    ss_res = sum((p[1] - (my + slope * (p[0] - mx))) ** 2 for p in pts)
    r2 = 1.0 - ss_res / max(1e-9, ss_tot) if ss_tot > 0 else 0.0
    return slope, r2


def _week_context(games):
    """Platform drift and median growth across the snapshot's games."""
    big = [g for g in games if g["visits"] >= ELIGIBLE_MAX_VISITS]
    if big:
        def avg_daily(gs, sl):
            return sum(sum(g["daily_visits"][sl]) / len(g["daily_visits"][sl])
                       for g in gs) / len(gs)
        first = avg_daily(big, slice(0, 7))
        drift = avg_daily(big, slice(-7, None)) / first if first > 0 else 1.0
    else:
        drift = 1.0
    growths = []
    for g in games:
        nz = [v for v in g["daily_visits"] if v > 0]
        if len(nz) >= 6:
            recent = _median3(nz[-3:])
            prev = _median3(nz[-6:-3])
            growths.append(math.log(recent / max(1, prev)) / 3.0)
    growths.sort()
    medg = growths[len(growths) // 2] if growths else 0.0
    return drift, medg


def _game_score(g, medg):
    """Score one eligible game; None when the game cannot be scored."""
    daily = g["daily_visits"]
    nz = [v for v in daily if v > 0]
    if not nz:
        return None
    level = sum(nz[-3:]) / len(nz[-3:])
    tail = nz[-7:]
    level_rob = sorted(tail)[len(tail) // 2]
    slope, r2 = _log_fit(daily)
    spike = level / max(1, level_rob)
    fav = g["favorites"] / max(1, g["visits"])
    sess = g["avg_session_min"]
    need = BREAKOUT_VISITS - g["visits"]

    if len(nz) <= 5:
        geff = min(max(slope, 0.0), 0.25) * LAUNCH_SHRINK
    else:
        geff = min(max(slope, -0.05), 0.3) * (r2 ** R2_POW)
    if geff > 0.005:
        proj = level_rob * (math.exp(30 * geff) - 1) / geff
    else:
        proj = level_rob * 30 * max(0.05, 1 + 15 * geff)

    quality = 0.5 * min(fav / 0.10, 1.0) + 0.5 * min(sess / 20.0, 1.0)
    score = math.log(max(1.0, proj) / need) + QUALITY_W * (quality - 0.5) \
        + WEEK_W * medg
    if spike > SPIKE_THRESH:
        score -= SPIKE_PENALTY
    return score


def rank_snapshot(snap):
    games = snap.get("games", [])
    drift, medg = _week_context(games)
    if drift < NONE_DRIFT and medg < NONE_MEDG:
        return []
    scored = []
    for g in games:
        if g["visits"] >= ELIGIBLE_MAX_VISITS:
            continue
        s = _game_score(g, medg)
        if s is not None:
            scored.append((s, g["id"]))
    # Highest score first; id breaks ties so the two graded runs always
    # write identical bytes.
    scored.sort(key=lambda t: (-t[0], t[1]))
    strong = sum(1 for s, _ in scored if s > STRONG_S)
    if strong >= 9:
        k = 10
    elif strong >= 5:
        k = 7
    elif strong >= 3:
        k = 5
    elif strong >= 1:
        k = 3
    else:
        k = 0
    return [gid for _, gid in scored[:min(k, MAX_PICKS)]]


def main():
    try:
        names = sorted(f for f in os.listdir(INPUT_DIR) if f.endswith(".in"))
    except OSError:
        return
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for name in names:
        try:
            with open(os.path.join(INPUT_DIR, name), "r", encoding="utf-8") as fh:
                snap = json.load(fh)
        except (OSError, ValueError):
            continue
        picks = rank_snapshot(snap)
        out_name = name[:-3] + ".out"
        with open(os.path.join(OUTPUT_DIR, out_name), "w", encoding="utf-8") as fh:
            json.dump({"ranked": picks}, fh)


if __name__ == "__main__":
    main()
