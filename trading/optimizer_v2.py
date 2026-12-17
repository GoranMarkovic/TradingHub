"""Bayesian walk-forward search with independent family studies and a cash option."""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from optimizer import prepare, windows, metrics, leaderboard
from compare_rotation import rotation
from walk_forward import PAIRS, simulate, validate_data

UNIVERSE = PAIRS + ",XRP/USDT,BNB/USDT,ADA/USDT"
RANGES = {"Rotation": ((4, 9), (4, 9)), "Trend": ((18, 36), (60, 85)),
          "Pullback": ((32, 52), (55, 80))}


def accepted(row):
    return (row["Trades"] >= 10 and row["Return"] > 0 and row["Drawdown"] <= 5
            and (row["PF"] is None or row["PF"] >= 1.15))


def select(rows):
    eligible = [r for r in rows if accepted(r)]
    best = max(eligible or rows, key=lambda r: (r["Score"], -r["Drawdown"], r["Trades"]))
    return dict(best, Enabled=bool(eligible))


def template(pairs=UNIVERSE):
    return dict(rotation("Standard"), Pairs=pairs, DynamicUniverse=True)


def train(data, folder, start):
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    bot = template()
    engine, frames, lo, hi = prepare(data, folder, start, bot)
    rows = []
    for family, (buy, sell) in RANGES.items():
        def objective(trial):
            point = dict(Family=family, Buy=trial.suggest_int("Buy", *buy),
                         Sell=trial.suggest_int("Sell", *sell), Top=trial.suggest_int("Top", 1, 5),
                         FeeMultiple=trial.suggest_float("FeeMultiple", 1, 4, step=.25),
                         MinAdx=trial.suggest_int("MinAdx", 10, 24, step=2))
            processed = {pair:engine.strategy.candidate(frame.copy(), bot, point)
                         for pair,frame in frames.items()}
            trades = engine.backtest(processed, lo, hi)["results"]
            profits = trades.sort_values("close_date",kind="stable").profit_abs.tolist() if len(trades) else []
            row = dict(**point, **metrics(profits, bot["Balance"]))
            rows.append(row)
            return row["Score"]

        sampler = optuna.samplers.TPESampler(seed=42, n_startup_trials=8)
        optuna.create_study(direction="maximize", sampler=sampler).optimize(objective, n_trials=24)
        print(start, family, select(rows[-24:]), flush=True)
        (folder/"trials.json").write_text(json.dumps(rows))


def run(args):
    validate_data(args.data, UNIVERSE.split(","), args.end-timedelta(days=args.days+91), args.end)
    starts = windows(args.end, args.days)

    def fold(start):
        folder = args.output / start.isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, __file__, str(args.data), str(folder), "--end", str(start),
                        "--train"], check=True, timeout=3600)
        rows = json.loads((folder/"trials.json").read_text())
        return dict(Start=str(start), **select(rows),
                    Families=[select([r for r in rows if r["Family"] == f]) for f in RANGES])

    with ThreadPoolExecutor(args.workers) as pool:
        schedule = list(pool.map(fold, starts))
    (args.output/"schedule.json").write_text(json.dumps(schedule))

    def evaluate(item):
        profile, days = item
        steps = [dict(s) for s in schedule if s["Start"] >= str(args.end-timedelta(days=days))]
        if profile == "V2-Unrestricted":
            for step in steps:
                step["Enabled"] = True
        bot = template(PAIRS if profile == "V2-Three" else UNIVERSE)
        bot["V2Steps"] = steps
        return simulate(args, profile, days, "test", 4, bot)

    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(evaluate, [(p,d) for d in (90,180,365) if d <= args.days
                                       for p in ("V2","V2-Three","V2-Unrestricted")]))
    (args.output/"summary.json").write_text(json.dumps(rows, default=str))
    report = leaderboard(args.output)
    report["Version"] = 2
    (args.output/"report.json").write_text(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--days", type=int, choices=(90,180,365), default=365)
    parser.add_argument("--workers", type=int, choices=range(1,5), default=1)
    parser.add_argument("--train", action="store_true")
    args = parser.parse_args()
    if args.train:
        train(args.data, args.output, args.end)
    else:
        run(args)
