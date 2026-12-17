"""Deterministic Optuna search with real Freqtrade fills and rolling evaluation."""
import argparse
import json
import subprocess
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

from compare_rotation import rotation
from configuration import config
from walk_forward import PAIRS, simulate, validate_data

SPACE = dict(Buy=[5, 7], Sell=[4, 5, 6, 7, 8], Top=[1, 2],
             FeeMultiple=[1., 1.5, 2., 2.5, 3.])


def metrics(profits, balance):
    equity = peak = balance
    drawdown = gain = loss = 0.
    for value in profits:
        equity += value
        peak = max(peak, equity)
        drawdown = max(drawdown, (peak-equity)/peak)
        gain += max(value, 0)
        loss -= min(value, 0)
    pf = gain/loss if loss else None
    count = len(profits)
    net = (equity-balance)/balance * 100
    capped = min(3., pf) if loss else (3. if gain else 0.)
    score = net - 50*drawdown + capped - 1 - max(0, 10-count)
    return dict(Return=round(net, 6), Drawdown=round(drawdown*100, 6), Trades=count,
                PF=round(pf, 5) if pf is not None else None, Score=round(score, 6))


def windows(end, days):
    # Align the last 90 days for every horizon. Keep a five-day stub with the first fold.
    starts = [end-timedelta(days=days)]
    while (end-starts[-1]).days > 95:
        starts.append(end-timedelta(days=((end-starts[-1]).days//90-1)*90))
    return starts


def prepare(data, folder, start, bot):
    from freqtrade.commands import Arguments
    from freqtrade.commands.optimize_commands import setup_optimize_configuration
    from freqtrade.enums import RunMode
    from freqtrade.optimize.backtesting import Backtesting
    from freqtrade.data.converter import trim_dataframes
    from freqtrade.data.history import get_timerange
    cfg = config(bot, "search", "", ("unused", "unused"))
    del cfg["api_server"]
    path = folder / "train.json"
    path.write_text(json.dumps(cfg))
    last = start-timedelta(days=1)
    first = last-timedelta(days=90)
    argv = ["backtesting", "--userdir", str(folder), "--config", str(path),
            "--datadir", str(data), "--enable-protections", "--strategy-path",
            str(Path(__file__).parent/"strategies"), "--cache", "none",
            "--timerange", f"{first:%Y%m%d}-{last:%Y%m%d}"]
    engine = Backtesting(setup_optimize_configuration(Arguments(argv).get_parsed_arg(), RunMode.BACKTEST))
    import logging
    logging.getLogger("freqtrade.resolvers.iresolver").setLevel(logging.WARNING)
    raw, period = engine.load_bt_data()
    engine._set_strategy(engine.strategylist[0])
    frames = engine.strategy.advise_all_indicators(raw)
    lo, hi = get_timerange(trim_dataframes(frames, period, engine.required_startup))
    if lo.date() != first or hi.date() != last:
        raise ValueError("Incomplete training period")
    return engine, frames, lo, hi


def train(data, folder, start):
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    bot = rotation("Standard")
    engine, frames, lo, hi = prepare(data, folder, start, bot)
    rows = []

    def objective(trial):
        point = {k:trial.suggest_categorical(k,v) for k,v in SPACE.items()}
        processed = {k:engine.strategy.apply_limits(df.copy(), bot, *point.values())
                     for k,df in frames.items()}
        trades = engine.backtest(processed, lo, hi)["results"]
        profits = trades.sort_values("close_date", kind="stable").profit_abs.tolist() if len(trades) else []
        row = dict(**point, **metrics(profits, bot["Balance"]))
        rows.append(row)
        if len(rows) % 10 == 0:
            print(start, len(rows), flush=True)
        return row["Score"]

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.GridSampler(SPACE, seed=42))
    study.optimize(objective, n_trials=100)
    rows.sort(key=lambda r: (-r["Score"], r["Drawdown"], -r["Trades"]))
    (folder/"trials.json").write_text(json.dumps(rows))
    print("Best", rows[0], flush=True)


def leaderboard(folder):
    rows = json.loads((folder/"summary.json").read_text())
    for row in rows:
        directory = folder / f"{row['Profile']}-{row['Days']}-test-{row['ATR']}"
        with zipfile.ZipFile(max(directory.glob("*.zip"))) as archive:
            filename = next(n for n in archive.namelist() if n.endswith(".json")
                            and "_config" not in n and "_Hub" not in n)
            trades = json.loads(archive.read(filename))["strategy"]["Hub"]["trades"]
        stats = metrics([t["profit_abs"] for t in sorted(trades, key=lambda t:t["close_timestamp"])], 1000)
        if abs(stats["Return"]-row["Return_pct"]) > 0.0001:
            raise ValueError("Trade ledger does not match return")
        row.update(PF=stats["PF"], Score=stats["Score"])
    return dict(Results=rows, Schedule=json.loads((folder/"schedule.json").read_text()))


def run(args):
    validate_data(args.data, PAIRS.split(","), args.end-timedelta(days=args.days+91), args.end)
    starts = windows(args.end, args.days)
    schedule = []
    for start in starts:
        folder = args.output / start.isoformat()
        folder.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, __file__, str(args.data), str(folder), "--end", str(start),
                        "--train"], check=True, timeout=3600)
        best = json.loads((folder/"trials.json").read_text())[0]
        schedule.append(dict(Start=str(start), **best))
    (args.output/"schedule.json").write_text(json.dumps(schedule))
    rows = []
    for days in (90, 180, 365):
        if days > args.days:
            continue
        for profile in ("Optimizer", "NoFeeGate"):
            steps = [dict(s) for s in schedule if s["Start"] >= str(args.end-timedelta(days=days))]
            if profile == "NoFeeGate":
                for s in steps:
                    s["FeeMultiple"] = 0
            bot = rotation("Standard")
            bot["Schedule"] = steps
            row = simulate(args, profile, days, "test", 4, bot)
            rows.append(row)
    (args.output/"summary.json").write_text(json.dumps(rows, default=str))
    (args.output/"report.json").write_text(json.dumps(leaderboard(args.output)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--days", type=int, choices=(90,180,365), default=365)
    parser.add_argument("--train", action="store_true")
    args = parser.parse_args()
    if args.train:
        train(args.data, args.output, args.end)
    else:
        run(args)
