"""Fixed rebound profiles, execution stress and matched controls on spot candles."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from pathlib import Path
import zipfile

import pandas as pd
from optimizer import leaderboard
from recovery_study import check_history, recovery
from strategies.Hub import Hub
from walk_forward import PAIRS, simulate

SHARED = ("V5-Shared", "V5-Shared-Cost", "V5-Shared-Lag")
PROFILES = ("V5", "V5-Fast", "V5-Slow", "V5-One", "V5-Cost", "V5-Lag", "V5-NoGate", *SHARED,
            "Recovery-Three", "Core")
PERIODS = (90, 180, 365, 1358)


def rebound(profile="V5"):
    if profile not in PROFILES:
        raise ValueError("Unknown study profile")
    if not profile.startswith("V5"):
        return recovery(profile)
    b = recovery("Recovery-Three")
    b.update(Strategy="Rebound", Target=8, StopLoss=8, Positions=1 if profile=="V5-One" else 3,
             Fee=.2 if profile.endswith("-Cost") else .1, DelayEntry=profile.endswith("-Lag"),
             IgnoreRegime=profile=="V5-NoGate")
    b["Parameters"].update(Hours={"V5-Fast":12, "V5-Slow":48}.get(profile,24),
                           Volume=6, Bounce=2, Drawdown=5, Band=3, ShareRisk=int(profile in SHARED))
    return b


def attribution(trades, week):
    # Use the last completed candle before each entry, including for delayed orders.
    rows = {k:dict(Trades=0, Net_USDT=0.) for k in ("Down","Flat","Up","Unknown")}
    for trade in trades:
        when = pd.Timestamp(trade["open_timestamp"], unit="ms", tz="UTC") - pd.Timedelta(minutes=15)
        value = week.get(when)
        bucket = "Unknown" if pd.isna(value) else "Down" if value < -3 else "Up" if value > 3 else "Flat"
        rows[bucket]["Trades"] += 1
        rows[bucket]["Net_USDT"] += trade["profit_abs"]
    for row in rows.values():
        row["Net_USDT"] = round(row["Net_USDT"], 6)
    return rows


def rally_breakdown(trades, week):
    bull = [t for t in trades if Hub.is_rally(t["enter_tag"])]
    def stats(group):
        return dict(Trades=len(group), Net_USDT=round(sum(t["profit_abs"] for t in group),6))
    pairs = {pair:stats([t for t in bull if t["pair"]==pair]) for pair in PAIRS.split(",")}
    bands = {name:[] for name in ("Other","Above3","Above6","Above10")}
    for trade in bull:
        when = pd.Timestamp(trade["open_timestamp"],unit="ms",tz="UTC")-pd.Timedelta(minutes=15)
        move = week.get(when,float("nan"))
        band = "Above10" if move>10 else "Above6" if move>6 else "Above3" if move>3 else "Other"
        bands[band].append(trade)
    return dict(RallyTrades=len(bull),RallyNet=stats(bull)["Net_USDT"],RallyPairs=pairs,
                RallyBands={key:stats(group) for key,group in bands.items()})


def closed_windows(trades, end, days, width):
    # End-aligned (left, right] windows within one continuous simulation.
    count = days // width
    boundary = int(pd.Timestamp(end,tz="UTC").timestamp())*1000
    values = [0.] * count
    for trade in trades:
        age = boundary - trade["close_timestamp"]
        if 0 <= age < count * width * 86400000:
            values[-1-age//(width*86400000)] += trade["profit_abs"]
    return [round(v,6) for v in values]


def run(args, profiles=PROFILES, factory=rebound, version=5):
    horizons = [args.days] if args.single else [n for n in PERIODS if n <= args.days]
    for pair in PAIRS.split(","):
        file = args.data / (pair.replace("/", "_")+"-15m.feather")
        bars = pd.read_feather(file,columns=["date","close","volume"])
        check_history(bars.date,args.end-timedelta(days=args.days),args.end,pair)
        if (bars.date < pd.Timestamp(args.end-timedelta(days=args.days),tz="UTC")).sum() < 700:
            raise ValueError(f"Missing warm-up: {pair}")
        if pair == "BTC/USDT":
            week = Hub.btc_week(bars)
    def test(item):
        profile, days = item
        row = simulate(args,profile,days,"test",0,factory(profile))
        folder = args.output / f"{profile}-{days}-test-0"
        with zipfile.ZipFile(max(folder.glob("*.zip"))) as z:
            name = next(n for n in z.namelist() if n.endswith(".json") and "_config" not in n and "_Hub" not in n)
            trades = json.loads(z.read(name))["strategy"]["Hub"]["trades"]
        row["Regimes"] = attribution(trades,week)
        if version == 7:
            row["Blocks90"] = closed_windows(trades,args.end,days,90)
            row["Blocks180"] = closed_windows(trades,args.end,days,180)
        if version in (6,7):
            row.update(rally_breakdown(trades,week))
            if profile.startswith(("V6","V7")) and not profile.endswith("-Lag") and (
                    row["RallyTrades"] != row["Regimes"]["Up"]["Trades"] or
                    abs(row["RallyNet"]-row["Regimes"]["Up"]["Net_USDT"]) > .00001):
                raise ValueError("Rally entries outside rising BTC regime")
        if abs(sum(r["Net_USDT"] for r in row["Regimes"].values())-row["Net_USDT"]) > .00001:
            raise ValueError("Regime attribution mismatch")
        return row
    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(test, [(p,n) for n in reversed(horizons) for p in profiles]))
    (args.output/"summary.json").write_text(json.dumps(rows,default=str))
    (args.output/"schedule.json").write_text("[]")
    (args.output/"report.json").write_text(json.dumps(dict(leaderboard(args.output),Version=version)))


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--end",type=date.fromisoformat,required=True)
    parser.add_argument("--days",type=int,choices=(*PERIODS,240),default=365)
    parser.add_argument("--workers",type=int,choices=range(1,5),default=1)
    parser.add_argument("--single",action="store_true")
    args = parser.parse_args()
    if args.days == 240:
        args.single = True
    return args


if __name__ == "__main__":
    run(arguments())

