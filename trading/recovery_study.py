"""Fixed candidates and adverse execution controls. No automatic selection."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from optimizer import leaderboard
from optimizer_v2 import UNIVERSE
from walk_forward import simulate, PAIRS

PROFILES = ("Recovery", "Recovery-Fast", "Recovery-Slow", "Recovery-Cost", "Recovery-Lag",
            "Recovery-Three", "Recovery-One", "Core", "Core-Cost", "Core-Lag")


def recovery(profile="Recovery"):
    if profile not in PROFILES:
        raise ValueError("Unknown recovery profile")
    core = profile.startswith("Core")
    return dict(Strategy="Recovery", Pairs=PAIRS if core or profile=="Recovery-Three" else UNIVERSE,
                Frame="15m", Balance=1000, Stake=250, Positions=1 if core or profile=="Recovery-One" else 3,
                Fee=.2 if profile.endswith("-Cost") else .1, StopLoss=5, Target=4, DailyLimit=5,
                Trailing=False, MultiTimeframe=False, BtcFilter=False, Threshold=20,
                CooldownCandles=48, LossCooldownCandles=96, SignalReset=True,
                DelayEntry=profile.endswith("-Lag"),
                Parameters=dict(Window=4,Drop=8 if core or profile=="Recovery-Slow" else 6,
                                Reclaim=1 if profile=="Recovery-Fast" else 2,Hours=12,RiskPct=.5))


def check_history(dates, start, end, pair):
    import pandas as pd
    required = pd.date_range(start-timedelta(days=2),end,freq="15min",tz="UTC")
    if not dates.is_unique or not dates.is_monotonic_increasing or not required.isin(dates).all():
        raise ValueError(f"Incomplete 15m history: {pair}")


def run(args):
    import pandas as pd
    for pair in UNIVERSE.split(","):
        file = args.data / (pair.replace("/", "_")+"-15m.feather")
        dates = pd.read_feather(file,columns=["date"]).date
        check_history(dates, args.end-timedelta(days=args.days), args.end, pair)
    def test(item):
        profile, days = item
        return simulate(args, profile, days, "test", 0, recovery(profile))

    horizons = [args.days] if args.single else [n for n in (90,180,365) if n <= args.days]
    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(test, [(p,d) for p in PROFILES for d in horizons]))
    (args.output/"schedule.json").write_text("[]")
    (args.output/"summary.json").write_text(json.dumps(rows,default=str))
    report = leaderboard(args.output)
    report["Version"] = 4
    (args.output/"report.json").write_text(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    period = parser.add_mutually_exclusive_group()
    period.add_argument("--days", type=int, choices=(90,180,365), default=365)
    period.add_argument("--start", type=date.fromisoformat, help="One continuous study, with no balance resets")
    parser.add_argument("--workers", type=int, choices=range(1,5), default=1)
    parser.add_argument("--single", action="store_true")
    args = parser.parse_args()
    if args.start:
        args.days = (args.end-args.start).days
        if args.days <= 0:
            parser.error("The start must precede the end.")
        args.single = True
    run(args)
