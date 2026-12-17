"""Run independent train/test splits on cached spot candles."""
import argparse
import csv
import json
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from configuration import config

PROFILES = {
    "Trend": dict(Threshold=25, Parameters=dict(Adx=14, Fast=20, Slow=50)),
    "Pullback": dict(Threshold=35, Parameters=dict(Rsi=21, Upper=70, Fast=30, Slow=90)),
}
PAIRS = "BTC/USDT,ETH/USDT,SOL/USDT"
MULTIPLES = (3, 4, 5)


def choose(rows):
    if min(r["Trades"] for r in rows) < 10:
        return 4, "sparse"
    best = max(rows, key=lambda r: (r["Net_USDT"], -r["Drawdown_pct"], -abs(r["ATR"]-4)))
    return best["ATR"], "trained"


def preset(profile):
    return dict(Strategy=profile, **PROFILES[profile], Pairs=PAIRS, Frame="15m", Balance=1000,
                Stake=250, Positions=3, Fee=0.1, StopLoss=5, Target=4, DailyLimit=5,
                Trailing=False, MultiTimeframe=True, HourlyRsiFloor=45, BtcFilter=True,
                VolatilityThreshold=1, ReducedStakePercent=50, AdaptiveAtr=True,
                TrailStartPercent=1, CooldownCandles=1, LossCooldownCandles=8, SignalReset=True)


def simulate(args, profile, days, phase, multiple, draft=None):
    split = args.end - timedelta(days=days)
    start, end = (split-timedelta(days=90), split) if phase == "train" else (split, args.end)
    directory = args.output / f"{profile}-{days}-{phase}-{multiple}"
    directory.mkdir(parents=True, exist_ok=True)
    bot = dict(draft or preset(profile), AtrStopMultiple=multiple)
    settings = config(bot, directory.name, "", ("unused", "unused"))
    del settings["api_server"]
    path = directory / "config.json"
    path.write_text(json.dumps(settings))
    strategy = Path(__file__).parent / "strategies"
    with (directory / "log").open("w") as log:
        subprocess.run(["freqtrade", "backtesting", "--userdir", str(directory), "--config", str(path),
                        "--datadir", str(args.data), "--enable-protections",
                        "--strategy-path", str(strategy), "--cache", "none",
                        "--timerange", f"{start:%Y%m%d}-{end:%Y%m%d}",
                        "--export-directory", str(directory)],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=1800)
    with zipfile.ZipFile(max(directory.glob("*.zip"))) as archive:
        result = next(n for n in archive.namelist() if n.endswith(".json")
                      and "_config" not in n and "_Hub" not in n)
        s = json.loads(archive.read(result))["strategy"]["Hub"]
    if (s["backtest_start"][:10] != str(start) or s["backtest_end"][:10] != str(end)
            or set(s["pairlist"]) != set(bot["Pairs"].split(",")) or not s["enable_protections"]
            or bool(s["use_custom_stoploss"]) != bool(multiple)):
        raise ValueError(f"Incomplete simulation: {directory}")
    trades = s["trades"]
    previous = {}
    fees = 0
    cash_flow = 0
    for t in sorted(trades, key=lambda t: t["open_timestamp"]):
        if t["open_timestamp"] < previous.get(t["pair"], 0):
            raise ValueError(f"Early reentry: {directory}")
        wait = bot.get("CooldownCandles", 0)
        if t["profit_abs"] < 0:
            wait = max(wait, bot.get("LossCooldownCandles", 0))
        previous[t["pair"]] = t["close_timestamp"] + wait * 900000
        for order in t["orders"]:
            value = order["amount"] * order["safe_price"]
            fees += value * (t["fee_open"] if order["ft_is_entry"] else t["fee_close"])
            cash_flow += -value if order["ft_is_entry"] else value
    if bot["Strategy"] in ("Recovery","Rebound","Rally","Pulse") and abs(cash_flow-fees-s["profit_total_abs"]) > .0001:
        raise ValueError(f"Filled orders do not reconcile: {directory}")
    row = dict(Profile=profile, Days=days, Phase=phase, Start=start, End=end, ATR=multiple,
               Trades=len(trades), Wins=s["wins"], Net_USDT=round(s["profit_total_abs"], 6),
               Return_pct=round(s["profit_total"]*100, 6),
               Drawdown_pct=round(s["max_drawdown_account"]*100, 6),
               Fees_USDT=round(fees, 4), Stops=sum(t["exit_reason"] in ("stop_loss","trailing_stop_loss") for t in trades))
    if bot["Strategy"] == "Rotation":
        row.update(Partial=sum(o["ft_order_tag"] == "scale_out" for t in trades for o in t["orders"]),
                   ROI=sum(t["exit_reason"] == "roi" for t in trades),
                   Trend=sum(t["enter_tag"].startswith("trend") for t in trades),
                   Range=sum(t["enter_tag"].startswith("range") for t in trades))
    if bot.get("Portfolio"):
        row.pop("Range")
        for family in ("Rotation","Pullback","Trend"):
            row[family] = sum(t["enter_tag"].startswith(family) for t in trades)
        row["MeanStake"] = round(sum(t["orders"][0]["amount"]*t["open_rate"] for t in trades)
                                 / max(len(trades),1), 4)
    print(row, flush=True)
    return row


def validate_data(data, pairs, start, end):
    import pandas as pd
    for pair in pairs:
        for frame in ("15m", "1h", "4h"):
            file = data / (pair.replace("/", "_")+"-"+frame+".feather")
            dates = pd.read_feather(file, columns=["date"]).date
            required = pd.date_range(start-timedelta(days=25), end,
                                     freq=frame.replace("15m","15min"), tz="UTC", inclusive="left")
            if not dates.is_unique or not dates.is_monotonic_increasing or not required.isin(dates).all():
                raise ValueError(f"Incomplete or unordered candles: {file}")


def evaluate_draft(bot, days, end, data, dest):
    args = argparse.Namespace(end=end, data=data, output=dest)
    training = [simulate(args, "draft", days, "train", m, bot) for m in MULTIPLES]
    selected, reason = choose(training)
    row = simulate(args, "draft", days, "test", selected, bot)
    (dest / "selection.json").write_text(json.dumps([*training, dict(row, Selection=reason)], default=str))
    return (f"Walk-forward · ATR {selected}× ({reason}, prior 90d) · "
            f"{row['Start']} to {end} UTC · {row['Trades']} trades · "
            f"{row['Net_USDT']:.2f} USDT ({row['Return_pct']:.2f}%) · "
            f"Wins {row['Wins']}/{row['Trades']} · Drawdown {row['Drawdown_pct']:.2f}%")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--end", required=True, type=date.fromisoformat)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    validate_data(args.data, PAIRS.split(","), args.end-timedelta(days=455), args.end)
    args.output.mkdir(parents=True, exist_ok=True)
    rows = []
    with ThreadPoolExecutor(args.workers) as pool:
        groups = {(p, n): [pool.submit(simulate, args, p, n, "train", m) for m in MULTIPLES]
                  for p in PROFILES for n in (365, 180, 90)}
        tests = []
        for (p, n), jobs in groups.items():
            training = [j.result() for j in jobs]
            selected, reason = choose(training)
            rows.extend(training)
            # Freeze selection before running the unseen window.
            for m in MULTIPLES:
                tests.append((pool.submit(simulate, args, p, n, "test", m),
                              reason if m == selected else "control"))
        for job, selection in tests:
            rows.append(dict(job.result(), Selection=selection))
    with (args.output/"results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[*rows[0], "Selection"])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
